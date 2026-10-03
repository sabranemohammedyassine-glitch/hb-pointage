"""Attendance service (DE-API-06): runs the engine for one (employee, work date) and
stores the result, and drains the recalculation queue (DE-JOB-02).

`input_hash` (FR-CAL-08) fingerprints everything the engine read, except the clock. A
recalculation whose hash and status are unchanged is skipped (BR-25). The clock only
decides whether an empty or open day is still running (SCHEDULED → ABSENT,
PRESENT → MISSING_OUT), which shows up as a status change.

The engine reads the *effective* punches (SDD §5.5): active corrections are applied over
the raw punches, which are never modified (FR-ANO-04). Dismissed anomalies no longer block
the day, and a day marked as an absence is calculated as excused.
"""

import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.engine.calculator import compute_day
from app.engine.categorizer import scale_categories
from app.engine.corrections import effective_punches
from app.engine.resolver import resolve
from app.engine.timeutil import attach, attach_window
from app.engine.types import CorrectionOp, DayInput, DayResult, EnginePunch, ResolvedDay
from app.modules.attendance import loader
from app.modules.attendance.models import (
    FINAL_VALIDATIONS,
    Anomaly,
    AttendanceDay,
    Correction,
    RecalcQueue,
)
from app.modules.org.models import Employee
from app.modules.org.repository import principal_sites
from app.modules.punch.models import Punch

# Validation decisions survive a recalculation only while the candidate is unchanged.
DECIDED = ("MANAGER_APPROVED", "MANAGER_REJECTED", "APPROVED", "REJECTED")
PUNCH_ACTIONS = ("ADD_PUNCH", "ADJUST_TIME", "NEUTRALIZE")
DRAIN_LOCK_KEY = 0x5052_4543  # "PREC": one queue drainer at a time (pg advisory lock)


@dataclass(frozen=True)
class Computed:
    day: AttendanceDay | None
    punch_ids: tuple[int, ...]
    skipped: bool


@dataclass(frozen=True)
class DayOverrides:
    """Day-level corrections that are not punches (FR-ANO-03)."""

    site_id: int | None = None
    absence_type: str | None = None
    dismissed: frozenset[tuple[str, int | None]] = frozenset()


def _json_default(value: object) -> object:
    if isinstance(value, set | frozenset):
        return sorted(value, key=str)  # sets have no stable order across processes
    return str(value)


def input_hash(inp: DayInput, overrides: DayOverrides | None = None) -> str:
    data = asdict(inp)
    data.pop("as_of")
    if overrides is not None and overrides.site_id is not None:
        data["site_override"] = overrides.site_id
    blob = json.dumps(data, sort_keys=True, default=_json_default, separators=(",", ":"))
    return hashlib.sha256(blob.encode()).hexdigest()


def _punch_ops(db: Session, punch_ids: list[int]) -> list[CorrectionOp]:
    """Corrections over these punches, oldest first, as engine operations."""
    if not punch_ids:
        return []
    rows = db.scalars(
        select(Correction)
        .where(Correction.punch_id.in_(punch_ids), Correction.action.in_(PUNCH_ACTIONS))
        .order_by(Correction.id)
    )
    ops: list[CorrectionOp] = []
    for c in rows:
        assert c.punch_id is not None
        if c.action == "ADD_PUNCH":
            # The added punch only counts while its correction is applied.
            if not c.applied:
                ops.append(CorrectionOp(c.punch_id, "DROP"))
        elif not c.applied:
            continue
        elif c.action == "NEUTRALIZE":
            ops.append(CorrectionOp(c.punch_id, "DROP"))
        else:
            new = c.new_value or {}
            ops.append(
                CorrectionOp(
                    c.punch_id,
                    "ADJUST",
                    datetime.fromisoformat(new["event_time"]),
                    new.get("punch_type"),
                )
            )
    return ops


def day_overrides(db: Session, employee_id: int, work_date: date) -> DayOverrides:
    day_id = db.scalar(
        select(AttendanceDay.id).where(
            AttendanceDay.employee_id == employee_id, AttendanceDay.work_date == work_date
        )
    )
    if day_id is None:
        return DayOverrides()
    site_id = absence = None
    for c in db.scalars(
        select(Correction)
        .where(
            Correction.attendance_day_id == day_id,
            Correction.action.in_(("CHANGE_SITE", "MARK_ABSENCE")),
        )
        .order_by(Correction.id)
    ):
        if not c.applied:
            continue
        new = c.new_value or {}
        if c.action == "CHANGE_SITE":
            site_id = new.get("site_id")
        else:
            absence = new.get("absence_type") or "CORRECTION"
    dismissed = frozenset(
        (a.code, a.punch_id)
        for a in db.scalars(
            select(Anomaly).where(
                Anomaly.attendance_day_id == day_id, Anomaly.status == "DISMISSED"
            )
        )
    )
    return DayOverrides(site_id=site_id, absence_type=absence, dismissed=dismissed)


def _excused(rd: ResolvedDay | None, work_date: date, tz: str, label: str) -> ResolvedDay:
    """The day as an absence (MARK_ABSENCE correction), whatever the schedule said."""
    return ResolvedDay(
        work_date=work_date,
        kind="EXCUSED",
        source="ABSENCE",
        tz=tz,
        schedule_id=rd.schedule_id if rd else None,
        schedule_version=rd.schedule_version if rd else None,
        label=label,
    )


def _local_midnight(day: date, tz: str) -> datetime:
    return datetime.combine(day, time(0), tzinfo=ZoneInfo(tz))


@dataclass(frozen=True)
class _Frame:
    """The day, its neighbours, the rule set and the raw punches around it."""

    tz: str
    days: list[date]
    resolved: dict[date, ResolvedDay | None]
    loaded: loader.LoadedRules
    windows: list[Any]
    holidays: frozenset[date]
    rows: list[Punch]


def _frame(db: Session, employee: Employee, work_date: date) -> _Frame:
    days = [work_date - timedelta(days=1), work_date, work_date + timedelta(days=1)]
    ctx = loader.context_for(db, employee, days[0], days[-1])
    resolved: dict[date, ResolvedDay | None] = {d: resolve(d, ctx) for d in days}
    rd = resolved[work_date]
    plan_rule_set = None
    if rd is not None and rd.schedule_id is not None:
        plan_rule_set = loader.PlanCache(db).get(rd.schedule_id).rule_set_id
    loaded = loader.rules_for(db, employee.company_id, plan_rule_set, work_date, ctx.tz)
    rules = loaded.rules
    windows = [
        w
        for d in days
        if (w := attach_window(resolved[d], rules.attach_early_min, rules.max_shift_minutes))
    ]
    rows = loader.punches_between(
        db,
        employee.id,
        _local_midnight(days[0], ctx.tz),
        _local_midnight(days[-1] + timedelta(days=1), ctx.tz),
    )
    holidays = frozenset(d for d in ctx.holidays if d in days)
    return _Frame(ctx.tz, days, resolved, loaded, windows, holidays, rows)


def _effective(db: Session, frame: _Frame) -> list[EnginePunch]:
    raw = [loader.engine_punch(p) for p in frame.rows]
    return effective_punches(raw, _punch_ops(db, [p.id for p in frame.rows]))


def build_input(
    db: Session,
    employee: Employee,
    work_date: date,
    as_of: datetime,
    overrides: DayOverrides | None = None,
) -> tuple[DayInput, list[Punch], loader.LoadedRules]:
    """Resolves the day and its neighbours, attaches the effective punches and loads the
    rule set. Returns the raw rows of the punches that attach to the day."""
    overrides = overrides or day_overrides(db, employee.id, work_date)
    frame = _frame(db, employee, work_date)
    effective = _effective(db, frame)
    attached = attach(effective, frame.windows, frame.tz)
    mine = [p for p in effective if attached[p.id] == work_date]
    by_id = {p.id: p for p in frame.rows}
    rd = frame.resolved[work_date]
    if overrides.absence_type is not None:
        rd = _excused(rd, work_date, frame.tz, overrides.absence_type)
    inp = DayInput(
        work_date=work_date,
        tz=frame.tz,
        resolved=rd,
        punches=tuple(mine),
        rules=frame.loaded.rules,
        holidays=frame.holidays,
        as_of=as_of,
        dismissed=overrides.dismissed,
    )
    return inp, [by_id[p.id] for p in mine], frame.loaded


def punch_view(
    db: Session, employee: Employee, work_date: date
) -> list[tuple[Punch, EnginePunch | None]]:
    """The raw punches of a day next to their effective version (None when a correction
    removed it), for the day detail (FR-DSH-05). A punch belongs to the day when either
    its raw or its corrected time attaches to it."""
    frame = _frame(db, employee, work_date)
    raw = [loader.engine_punch(p) for p in frame.rows]
    effective = {p.id: p for p in _effective(db, frame)}
    raw_day = attach(raw, frame.windows, frame.tz)
    eff_day = attach(list(effective.values()), frame.windows, frame.tz)
    return [
        (row, effective.get(row.id) if eff_day.get(row.id) == work_date else None)
        for row in frame.rows
        if raw_day[row.id] == work_date or eff_day.get(row.id) == work_date
    ]


def _site_id(db: Session, employee_id: int, work_date: date, punches: list[Punch]) -> int | None:
    for p in punches:
        if p.site_id is not None:
            return p.site_id
    site = principal_sites(db, [employee_id], work_date).get(employee_id)
    return site[0] if site else None


def _values(
    result: DayResult, inp: DayInput, loaded: loader.LoadedRules, existing: AttendanceDay | None
) -> dict[str, Any]:
    rd = inp.resolved
    validation: str | None = result.validation_status
    retained = result.ot_retained_min
    status: str = result.status
    if (
        existing is not None
        and existing.validation_status in DECIDED
        and result.validation_status == "PENDING"
        and existing.ot_candidate_min == result.ot_candidate_min
    ):
        # Same candidate: the decisions taken so far still hold (SDD §8.3).
        validation, retained = existing.validation_status, existing.ot_retained_min
        if validation in FINAL_VALIDATIONS and status == "PENDING_VALIDATION":
            status = "VALID"
    return {
        "schedule_id": rd.schedule_id if rd else None,
        "schedule_version": rd.schedule_version if rd else None,
        "rule_set_id": loaded.row.id if loaded.row else None,
        "rule_set_version": loaded.row.version if loaded.row else None,
        "day_kind": result.day_kind,
        "expected_in": result.expected_in,
        "expected_out": result.expected_out,
        "actual_in": result.actual_in,
        "actual_out": result.actual_out,
        "late_min": result.late_min,
        "late_retained_min": result.late_retained_min,
        "early_min": result.early_min,
        "early_retained_min": result.early_retained_min,
        "gross_min": result.gross_min,
        "break_min": result.break_min,
        "net_min": result.net_min,
        "target_min": result.target_min,
        "normal_min": result.normal_min,
        "surplus_net_min": result.surplus_net_min,
        "after_end_min": result.after_end_min,
        "ot_candidate_min": result.ot_candidate_min,
        "untracked_surplus_min": result.untracked_surplus_min,
        "ot_retained_min": retained,
        "ot_by_category": dict(result.ot_by_category),
        "ot_retained_by_category": scale_categories(result.ot_by_category, retained or 0),
        "status": status,
        "validation_status": validation,
    }


def _sync_anomalies(
    db: Session, day: AttendanceDay, result: DayResult, actor_id: int | None = None
) -> None:
    """Opens new engine anomalies and closes those that no longer apply (SDD §8.2).

    An anomaly that disappears after a correction is RESOLVED by its author; otherwise it
    is AUTO_CLEARED. A resolved anomaly that comes back (the correction was reverted) is
    reopened. A dismissed one stays dismissed.
    """
    wanted = {a.key: a for a in result.anomalies}
    rows = list(db.scalars(select(Anomaly).where(Anomaly.attendance_day_id == day.id)))
    known = {(r.code, r.punch_id) for r in rows if r.status in ("OPEN", "RESOLVED", "DISMISSED")}
    now = utcnow()
    for r in rows:
        key = (r.code, r.punch_id)
        if r.status == "OPEN" and key not in wanted:
            if actor_id is not None:
                r.status, r.resolved_by, r.resolved_at = "RESOLVED", actor_id, now
            else:
                r.status = "AUTO_CLEARED"
        elif r.status == "RESOLVED" and key in wanted:
            r.status, r.resolved_by, r.resolved_at = "OPEN", None, None
    for key, a in wanted.items():
        if key not in known:
            db.add(
                Anomaly(
                    attendance_day_id=day.id,
                    punch_id=a.punch_id,
                    code=a.code,
                    severity="BLOCKING" if a.blocking else "WARNING",
                )
            )


def recompute_day(
    db: Session,
    employee_id: int,
    work_date: date,
    as_of: datetime | None = None,
    actor_id: int | None = None,
) -> Computed:
    """Recalculates and upserts one day in the caller's transaction (not committed).

    `actor_id` is the user whose correction triggered the recalculation: the anomalies it
    fixes are marked RESOLVED by that user.
    """
    employee = db.get(Employee, employee_id)
    assert employee is not None
    existing = db.scalar(
        select(AttendanceDay).where(
            AttendanceDay.employee_id == employee_id, AttendanceDay.work_date == work_date
        )
    )
    overrides = day_overrides(db, employee_id, work_date)
    inp, punches, loaded = build_input(db, employee, work_date, as_of or utcnow(), overrides)
    ids = tuple(p.id for p in punches)
    if existing is not None and existing.locked:
        return Computed(existing, ids, skipped=True)
    if existing is None and inp.resolved is None and not punches:
        return Computed(None, ids, skipped=True)  # nothing scheduled, nothing punched
    result = compute_day(inp)
    digest = input_hash(inp, overrides)
    values = _values(result, inp, loaded, existing)
    if (
        existing is not None
        and existing.input_hash == digest
        and existing.status == values["status"]
    ):
        return Computed(existing, ids, skipped=True)

    values |= {
        "site_id": overrides.site_id or _site_id(db, employee_id, work_date, punches),
        "computed_at": utcnow(),
        "input_hash": digest,
    }
    upsert = (
        insert(AttendanceDay)
        .values(employee_id=employee_id, work_date=work_date, **values)
        .on_conflict_do_update(
            constraint="uq_attendance_day_employee_date",
            set_=values | {"updated_at": utcnow()},
        )
        .returning(AttendanceDay.id)
    )
    day_id = db.scalar(upsert)
    day = db.get(AttendanceDay, day_id, populate_existing=True)
    assert day is not None
    _sync_anomalies(db, day, result, actor_id)
    db.flush()
    return Computed(day, ids, skipped=False)


def recompute_now(
    db: Session,
    employee_id: int,
    dates: list[date],
    as_of: datetime | None = None,
    actor_id: int | None = None,
) -> dict[date, Computed]:
    """Inline recalculation (e.g. right after a punch); removes those days from the queue."""
    out = {d: recompute_day(db, employee_id, d, as_of, actor_id) for d in dates}
    db.execute(
        delete(RecalcQueue).where(
            RecalcQueue.employee_id == employee_id, RecalcQueue.work_date.in_(dates)
        )
    )
    return out


def drain(db: Session, limit: int = 500) -> int:
    """Processes up to `limit` queued days; returns how many were processed.

    Commits once at the end. A transaction-level advisory lock keeps two drainers (worker,
    API) from working at the same time; rows are also claimed with SKIP LOCKED.
    """
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": DRAIN_LOCK_KEY}):
        return 0
    rows = list(
        db.scalars(
            select(RecalcQueue)
            .order_by(RecalcQueue.enqueued_at, RecalcQueue.id)
            .limit(limit)
            .with_for_update(skip_locked=True)
        )
    )
    now = utcnow()
    for row in rows:
        recompute_day(db, row.employee_id, row.work_date, now)
        db.delete(row)
    db.commit()
    return len(rows)
