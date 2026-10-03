"""Anomaly queue and corrections (DE-API-07, FR-ANO-02…06, FR-VAL-06, SDD §7.5).

A correction never modifies a raw punch (FR-ANO-04). It is stored with its old and new
values, audited, and the day is recalculated from the effective punches (SDD §5.5):

- ADD_PUNCH inserts a new punch with source HR_CORRECTION (the table is insert-only);
  reverting the correction removes that punch from the effective list;
- ADJUST_TIME and NEUTRALIZE exist only as corrections over the raw punch;
- CHANGE_SITE, MARK_ABSENCE and DISMISS_ANOMALY change the day, not its punches.

A Manager may correct only when the rule set allows it (`manager_can_correct`); the
correction then waits for HR confirmation before it applies (FR-VAL-06).
"""

import uuid
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import Principal
from app.core.errors import ApiError, conflict, forbidden
from app.core.timeutil import local_date, utcnow
from app.modules.anomalies import schemas as s
from app.modules.attendance import loader
from app.modules.attendance import service as attendance
from app.modules.attendance.models import Anomaly, AttendanceDay, Correction, OtValidation
from app.modules.attendance.schemas import AnomalyOut
from app.modules.attendance.views import day_out
from app.modules.audit import service as audit
from app.modules.audit.models import AuditLog
from app.modules.org.models import AppUser, Employee, Site
from app.modules.punch.models import Punch
from app.modules.rules.models import RuleSet
from app.modules.rules.service import effective_rule_set

PUNCH_ACTIONS = ("ADD_PUNCH", "ADJUST_TIME", "NEUTRALIZE")
MAX_SHIFT = timedelta(hours=24)  # an adjusted time stays within a day of the raw one


def rule_set_of(db: Session, day: AttendanceDay, employee: Employee) -> RuleSet | None:
    """The rule-set version the day was calculated with, else the one in force."""
    if day.rule_set_id is not None:
        return db.get(RuleSet, day.rule_set_id)
    return effective_rule_set(db, employee.company_id, utcnow())


def ensure_open(day: AttendanceDay) -> None:
    if day.locked:
        raise conflict("PERIOD_LOCKED", "Period locked", "Unlock the month to change this day")


def _employee(db: Session, day: AttendanceDay) -> Employee:
    emp = db.get(Employee, day.employee_id)
    assert emp is not None
    return emp


def _day(db: Session, day_id: int) -> AttendanceDay:
    day = db.get(AttendanceDay, day_id)
    assert day is not None
    return day


def _record(
    db: Session,
    p: Principal,
    day: AttendanceDay,
    employee: Employee,
    action: str,
    c: Correction,
    reason: str,
    old: dict[str, Any] | None = None,
) -> None:
    new = {"correction_id": c.id, "action": c.action, "status": c.status} | (c.new_value or {})
    audit.record(
        db,
        p,
        "attendance_day",
        day.id,
        action,
        old=old if old is not None else c.old_value,
        new=new,
        reason=reason,
        company_id=employee.company_id,
    )


def _own_punch(db: Session, employee: Employee, punch_id: int) -> Punch:
    punch = db.get(Punch, punch_id)
    if punch is None or punch.employee_id != employee.id:
        raise ApiError(422, "PUNCH_NOT_FOUND", "Punch not found for this employee")
    return punch


def _current_time(db: Session, punch: Punch) -> dict[str, Any]:
    """The punch as the engine currently sees it: raw, or after its latest adjustment."""
    value: dict[str, Any] = {
        "event_time": punch.event_time.isoformat(),
        "punch_type": punch.punch_type,
    }
    for c in db.scalars(
        select(Correction)
        .where(Correction.punch_id == punch.id, Correction.action == "ADJUST_TIME")
        .order_by(Correction.id)
    ):
        if c.applied and c.new_value:
            value = {"event_time": c.new_value["event_time"], "punch_type": value["punch_type"]}
            value["punch_type"] = c.new_value.get("punch_type") or value["punch_type"]
    return value


def _is_neutralised(db: Session, punch_id: int) -> bool:
    return any(
        c.applied
        for c in db.scalars(
            select(Correction).where(
                Correction.punch_id == punch_id, Correction.action == "NEUTRALIZE"
            )
        )
    )


def _values(
    db: Session, day: AttendanceDay, employee: Employee, body: s.CorrectionIn
) -> tuple[dict[str, Any] | None, dict[str, Any]]:
    """Checks the request against the day and returns (old value, new value)."""
    tz = loader.company_tz(db, employee)
    if body.action == "ADD_PUNCH":
        assert body.event_time is not None
        if local_date(body.event_time, tz) not in (day.work_date, day.work_date + timedelta(1)):
            raise ApiError(422, "TIME_OUTSIDE_DAY", "The punch time must be on this work day")
        return None, {"event_time": body.event_time.isoformat(), "punch_type": body.punch_type}
    if body.action in ("ADJUST_TIME", "NEUTRALIZE"):
        assert body.punch_id is not None
        punch = _own_punch(db, employee, body.punch_id)
        if punch.source == "HR_CORRECTION":
            raise ApiError(
                422, "CORRECTION_PUNCH", "Revert the correction that added this punch instead"
            )
        if _is_neutralised(db, punch.id):
            raise conflict("PUNCH_NEUTRALISED", "This punch is already neutralised")
        old = _current_time(db, punch)
        if body.action == "NEUTRALIZE":
            return old, {"neutralised": True}
        assert body.event_time is not None
        if abs(body.event_time - punch.event_time) > MAX_SHIFT:
            raise ApiError(422, "TIME_TOO_FAR", "An adjustment stays within 24 h of the punch")
        new: dict[str, Any] = {"event_time": body.event_time.isoformat()}
        if body.punch_type is not None:
            new["punch_type"] = body.punch_type
        return old, new
    if body.action == "CHANGE_SITE":
        site = db.get(Site, body.site_id)
        if site is None or site.company_id != employee.company_id:
            raise ApiError(422, "SITE_NOT_FOUND", "Site not found in this company")
        return {"site_id": day.site_id}, {"site_id": site.id, "site_name": site.name}
    if body.action == "MARK_ABSENCE":
        return {"status": day.status}, {"absence_type": body.absence_type or "OTHER"}
    # DISMISS_ANOMALY
    anomaly = db.get(Anomaly, body.anomaly_id)
    if anomaly is None or anomaly.attendance_day_id != day.id:
        raise ApiError(422, "ANOMALY_NOT_FOUND", "Anomaly not found on this day")
    if anomaly.status != "OPEN":
        raise conflict("ANOMALY_NOT_OPEN", "Only an open anomaly can be dismissed")
    return {"status": "OPEN", "code": anomaly.code}, {"status": "DISMISSED", "code": anomaly.code}


def _apply(
    db: Session, p: Principal, day: AttendanceDay, employee: Employee, c: Correction
) -> None:
    """Side effects of a correction that becomes active, then the recalculation."""
    now = utcnow()
    new = c.new_value or {}
    if c.action == "ADD_PUNCH":
        punch = Punch(
            client_uuid=uuid.uuid4(),
            employee_id=employee.id,
            site_id=day.site_id,
            punch_type=new["punch_type"],
            source="HR_CORRECTION",
            server_received_at=now,
            event_time=datetime.fromisoformat(new["event_time"]),
            status="ACCEPTED",
            comment=f"Correction #{c.id}: {c.reason}",
        )
        db.add(punch)
        db.flush()
        c.punch_id = punch.id
    elif c.action == "DISMISS_ANOMALY":
        anomaly = db.get(Anomaly, c.anomaly_id)
        assert anomaly is not None
        if anomaly.status == "OPEN":
            anomaly.status, anomaly.resolved_by, anomaly.resolved_at = "DISMISSED", p.id, now
            anomaly.comment = c.reason
    db.flush()
    _recalculate(db, p, day, employee, c.action)


def _recalculate(
    db: Session, p: Principal, day: AttendanceDay, employee: Employee, action: str
) -> None:
    d = day.work_date
    dates = [d - timedelta(days=1), d, d + timedelta(days=1)] if action in PUNCH_ACTIONS else [d]
    attendance.recompute_now(db, employee.id, dates, actor_id=p.id)


def create(db: Session, p: Principal, day: AttendanceDay, body: s.CorrectionIn) -> Correction:
    """Records a correction; applies it at once unless it waits for HR (FR-VAL-06)."""
    ensure_open(day)
    employee = _employee(db, day)
    status = "ACTIVE"
    if p.manager_scoped:
        rules = rule_set_of(db, day, employee)
        if rules is None or not rules.manager_can_correct:
            raise forbidden("Managers cannot correct days under this rule set")
        status = "PENDING_HR"
    old, new = _values(db, day, employee, body)
    c = Correction(
        attendance_day_id=day.id,
        punch_id=body.punch_id if body.action in ("ADJUST_TIME", "NEUTRALIZE") else None,
        anomaly_id=body.anomaly_id if body.action == "DISMISS_ANOMALY" else None,
        action=body.action,
        old_value=old,
        new_value=new,
        reason=body.reason,
        status=status,
        user_id=p.id,
    )
    db.add(c)
    db.flush()
    _record(db, p, day, employee, f"CORRECTION_{body.action}", c, body.reason)
    if status == "ACTIVE":
        _apply(db, p, day, employee, c)
    return c


def _pending(db: Session, c: Correction) -> AttendanceDay:
    if c.status != "PENDING_HR":
        raise conflict("CORRECTION_NOT_PENDING", "This correction is not waiting for HR")
    day = _day(db, c.attendance_day_id)
    ensure_open(day)
    return day


def confirm(db: Session, p: Principal, c: Correction, comment: str | None) -> Correction:
    day = _pending(db, c)
    employee = _employee(db, day)
    c.status, c.reviewed_by, c.reviewed_at = "ACTIVE", p.id, utcnow()
    db.flush()
    _record(db, p, day, employee, "CORRECTION_CONFIRMED", c, comment or c.reason, old={})
    _apply(db, p, day, employee, c)
    return c


def reject(db: Session, p: Principal, c: Correction, reason: str) -> Correction:
    day = _pending(db, c)
    employee = _employee(db, day)
    c.status, c.reviewed_by, c.reviewed_at = "REJECTED", p.id, utcnow()
    db.flush()
    _record(db, p, day, employee, "CORRECTION_REJECTED", c, reason, old={})
    return c


def revert(db: Session, p: Principal, c: Correction, reason: str) -> Correction:
    """Cancels an applied correction (FR-ANO-05); the revert is itself audited."""
    if not c.applied:
        raise conflict("CORRECTION_NOT_ACTIVE", "Only an applied correction can be reverted")
    day = _day(db, c.attendance_day_id)
    ensure_open(day)
    employee = _employee(db, day)
    c.reverted, c.reverted_by, c.reverted_at = True, p.id, utcnow()
    if c.action == "DISMISS_ANOMALY":
        anomaly = db.get(Anomaly, c.anomaly_id)
        if anomaly is not None and anomaly.status == "DISMISSED":
            anomaly.status, anomaly.resolved_by, anomaly.resolved_at = "OPEN", None, None
    db.flush()
    _record(db, p, day, employee, "CORRECTION_REVERTED", c, reason, old={})
    _recalculate(db, p, day, employee, c.action)
    return c


# --- Read side --------------------------------------------------------------------------


def _names(db: Session, ids: set[int | None]) -> dict[int, str]:
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    rows = db.execute(select(AppUser.id, AppUser.full_name).where(AppUser.id.in_(wanted)))
    return dict(rows.tuples().all())


def correction_out(
    db: Session, c: Correction, names: dict[int, str] | None = None
) -> s.CorrectionOut:
    names = names if names is not None else _names(db, {c.user_id})
    out = s.CorrectionOut.model_validate(c)
    out.user_name = names.get(c.user_id) if c.user_id else None
    return out


def _punches(db: Session, day: AttendanceDay, employee: Employee) -> list[s.DayPunchOut]:
    rows = []
    for row, eff in attendance.punch_view(db, employee, day.work_date):
        adjusted = eff is not None and (
            eff.at != row.event_time or eff.punch_type != row.punch_type
        )
        rows.append(
            s.DayPunchOut(
                id=row.id,
                punch_type=row.punch_type,
                source=row.source,
                status=row.status,
                event_time=row.event_time,
                effective_time=eff.at if eff else None,
                effective_type=eff.punch_type if eff else None,
                removed=eff is None,
                adjusted=adjusted,
                site_id=row.site_id,
                lat=row.lat,
                lng=row.lng,
                accuracy_m=row.accuracy_m,
                distance_m=row.distance_m,
                anomaly_code=row.anomaly_code,
                offline=row.offline,
                mock_location=row.mock_location,
                comment=row.comment,
            )
        )
    return rows


def detail(db: Session, day: AttendanceDay) -> s.AttendanceDayDetailOut:
    employee = _employee(db, day)
    base = day_out(db, day, employee)
    out = s.AttendanceDayDetailOut.model_validate(base.model_dump())
    site = db.get(Site, day.site_id) if day.site_id else None
    if site is not None:
        out.site = s.SiteGeo(
            id=site.id, name=site.name, lat=site.lat, lng=site.lng, radius_m=site.radius_m
        )
    out.punches = _punches(db, day, employee)
    anomalies = db.scalars(
        select(Anomaly).where(Anomaly.attendance_day_id == day.id).order_by(Anomaly.id)
    )
    out.all_anomalies = [AnomalyOut.model_validate(a) for a in anomalies]
    corrections = list(
        db.scalars(
            select(Correction).where(Correction.attendance_day_id == day.id).order_by(Correction.id)
        )
    )
    validations = list(
        db.scalars(
            select(OtValidation)
            .where(OtValidation.attendance_day_id == day.id)
            .order_by(OtValidation.id)
        )
    )
    logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.entity == "attendance_day", AuditLog.entity_id == day.id)
            .order_by(AuditLog.at, AuditLog.id)
        )
    )
    names = _names(
        db,
        {c.user_id for c in corrections}
        | {v.user_id for v in validations}
        | {a.user_id for a in logs},
    )
    out.corrections = [correction_out(db, c, names) for c in corrections]
    out.validations = []
    for v in validations:
        vo = s.OtValidationOut.model_validate(v)
        vo.user_name = names.get(v.user_id) if v.user_id else None
        out.validations.append(vo)
    out.audit = []
    for a in logs:
        ao = s.AuditOut.model_validate(a)
        ao.user_name = names.get(a.user_id) if a.user_id else None
        out.audit.append(ao)
    rules = rule_set_of(db, day, employee)
    if rules is not None:
        out.validation_levels = rules.validation_levels
        out.manager_can_correct = rules.manager_can_correct
    return out


def queue_row(db: Session, day: AttendanceDay, status: str) -> s.AnomalyQueueRow:
    out = day_out(db, day)
    rows = [
        a
        for a in db.scalars(
            select(Anomaly).where(Anomaly.attendance_day_id == day.id, Anomaly.status == status)
        )
    ]
    return s.AnomalyQueueRow(
        day=out,
        open_count=len(rows),
        blocking_count=sum(1 for a in rows if a.severity == "BLOCKING"),
        codes=sorted({a.code for a in rows}),
    )
