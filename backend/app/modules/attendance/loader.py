"""Builds engine inputs from the database (DE-API-06). Read-only.

Team and site schedule assignments are intersected here with the employee's team
memberships and site assignments, so the pure resolver only has to walk periods in
precedence order.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session

from app.engine.types import (
    AbsencePeriod,
    Category,
    DaySpec,
    EnginePunch,
    PlanAssignment,
    ResolverContext,
    Rules,
    SchedulePlan,
)
from app.modules.org.models import Assignment, Company, Employee, Site, TeamMember
from app.modules.planning.models import (
    Absence,
    Holiday,
    Schedule,
    ScheduleAssignment,
    ScheduleDay,
    ScheduleException,
)
from app.modules.punch.models import Punch
from app.modules.rules.models import PremiumCategory, RuleSet
from app.modules.rules.service import effective_rule_set

RULE_FIELDS = (
    "overtime_mode",
    "late_mode",
    "ot_validation",
    "weekly_base_min",
    "monthly_base_min",
    "daily_max_normal_min",
    "night_start",
    "night_end",
    "rest_weekday",
    "below_threshold_policy",
    "no_schedule_policy",
    "holiday_work_mode",
    "max_shift_minutes",
    "attach_early_min",
    "duplicate_window_sec",
)


def _overlaps(model: type, date_from: date, date_to: date):  # type: ignore[no-untyped-def]
    return and_(
        model.valid_from <= date_to,  # type: ignore[attr-defined]
        or_(model.valid_to.is_(None), model.valid_to >= date_from),  # type: ignore[attr-defined]
    )


def _intersect(
    a_from: date, a_to: date | None, b_from: date, b_to: date | None
) -> tuple[date, date | None] | None:
    start = max(a_from, b_from)
    ends = [d for d in (a_to, b_to) if d is not None]
    end = min(ends) if ends else None
    return None if end is not None and end < start else (start, end)


def _spec(row: ScheduleDay | ScheduleException) -> DaySpec:
    if isinstance(row, ScheduleException):
        return DaySpec(
            working=row.working,
            start_time=row.start_time,
            end_time=row.end_time,
            break_minutes=row.break_minutes,
            tol_late_min=row.tol_late_min,
            tol_early_min=row.tol_early_min,
        )
    return DaySpec(
        working=row.working,
        start_time=row.start_time,
        end_time=row.end_time,
        arrival_window_end=row.arrival_window_end,
        target_minutes=row.target_minutes,
        break_mode=row.break_mode,  # type: ignore[arg-type]
        break_minutes=row.break_minutes,
        break_min_presence=row.break_min_presence,
        tol_late_min=row.tol_late_min,
        tol_early_min=row.tol_early_min,
        ot_threshold_min=row.ot_threshold_min,
        max_close_time=row.max_close_time,
    )


class PlanCache:
    def __init__(self, db: Session) -> None:
        self.db = db
        self._plans: dict[int, SchedulePlan] = {}

    def get(self, schedule_id: int) -> SchedulePlan:
        if schedule_id not in self._plans:
            schedule = self.db.get(Schedule, schedule_id)
            assert schedule is not None
            rows = self.db.scalars(
                select(ScheduleDay).where(ScheduleDay.schedule_id == schedule_id)
            )
            days = {
                (r.rotation_index if r.rotation_index is not None else r.weekday or 0): _spec(r)
                for r in rows
            }
            self._plans[schedule_id] = SchedulePlan(
                id=schedule.id,
                version=schedule.version,
                schedule_type=schedule.schedule_type,  # type: ignore[arg-type]
                days=days,
                rotation_slots=schedule.rotation_slots,
                rotation_slot_days=schedule.rotation_slot_days,
                name=schedule.name,
                rule_set_id=schedule.rule_set_id,
            )
        return self._plans[schedule_id]


def _target_assignments(
    db: Session, target_type: str, target_id: int, date_from: date, date_to: date
) -> list[ScheduleAssignment]:
    stmt = select(ScheduleAssignment).where(
        ScheduleAssignment.target_type == target_type,
        ScheduleAssignment.target_id == target_id,
        _overlaps(ScheduleAssignment, date_from, date_to),
    )
    return list(db.scalars(stmt.order_by(ScheduleAssignment.valid_from)))


def _within(
    plans: PlanCache,
    rows: Iterable[ScheduleAssignment],
    period_from: date,
    period_to: date | None,
) -> list[PlanAssignment]:
    out: list[PlanAssignment] = []
    for a in rows:
        period = _intersect(a.valid_from, a.valid_to, period_from, period_to)
        if period is not None:
            out.append(
                # The rotation keeps its own anchor, not the intersected start.
                PlanAssignment(
                    plans.get(a.schedule_id),
                    period[0],
                    period[1],
                    a.rotation_anchor or a.valid_from,
                )
            )
    return out


def company_tz(db: Session, employee: Employee) -> str:
    company = db.get(Company, employee.company_id)
    return company.timezone if company else "Africa/Casablanca"


def context_for(
    db: Session, employee: Employee, date_from: date, date_to: date, plans: PlanCache | None = None
) -> ResolverContext:
    plans = plans or PlanCache(db)
    emp_id = employee.id
    own_rows = _target_assignments(db, "EMPLOYEE", emp_id, date_from, date_to)
    own = _within(plans, own_rows, date.min, None)

    team: list[PlanAssignment] = []
    memberships = db.scalars(
        select(TeamMember).where(
            TeamMember.employee_id == emp_id, _overlaps(TeamMember, date_from, date_to)
        )
    )
    team_ids_by_day: dict[date, list[int]] = {}
    for m in memberships:
        rows = _target_assignments(db, "TEAM", m.team_id, date_from, date_to)
        team += _within(plans, rows, m.valid_from, m.valid_to)
        day = date_from
        while day <= date_to:
            if m.valid_from <= day and (m.valid_to is None or day <= m.valid_to):
                team_ids_by_day.setdefault(day, []).append(m.team_id)
            day += timedelta(days=1)

    site: list[PlanAssignment] = []
    site_default: list[PlanAssignment] = []
    # Temporary assignments first: a temporary posting wins over the principal site.
    site_rows = db.execute(
        select(Assignment, Site)
        .join(Site, Site.id == Assignment.site_id)
        .where(Assignment.employee_id == emp_id, _overlaps(Assignment, date_from, date_to))
        .order_by(Assignment.kind.desc(), Assignment.valid_from)
    ).all()
    for a, s in site_rows:
        rows = _target_assignments(db, "SITE", s.id, date_from, date_to)
        site += _within(plans, rows, a.valid_from, a.valid_to)
        if s.default_schedule_id is not None:
            site_default.append(
                PlanAssignment(plans.get(s.default_schedule_id), a.valid_from, a.valid_to)
            )

    exceptions: dict[date, DaySpec] = {}
    team_ids = {t for ids in team_ids_by_day.values() for t in ids}
    for ex in db.scalars(
        select(ScheduleException).where(
            ScheduleException.active,
            ScheduleException.day.between(date_from, date_to),
            or_(
                ScheduleException.employee_id == emp_id,
                ScheduleException.team_id.in_(team_ids),
            ),
        )
    ):
        if ex.employee_id is not None:
            exceptions[ex.day] = _spec(ex)  # an employee exception beats a team one
        elif ex.team_id in team_ids_by_day.get(ex.day, []):
            exceptions.setdefault(ex.day, _spec(ex))

    absences = tuple(
        AbsencePeriod(a.date_from, a.date_to, a.absence_type)
        for a in db.scalars(
            select(Absence).where(
                Absence.employee_id == emp_id,
                Absence.active,
                Absence.date_to >= date_from,
                Absence.date_from <= date_to,
            )
        )
    )
    holidays = {
        h.day: h.label
        for h in db.scalars(
            select(Holiday).where(
                Holiday.company_id == employee.company_id,
                Holiday.active,
                Holiday.day.between(date_from, date_to),
            )
        )
    }
    return ResolverContext(
        tz=company_tz(db, employee),
        employee=tuple(own),
        team=tuple(team),
        site=tuple(site),
        site_default=tuple(site_default),
        exceptions=exceptions,
        absences=absences,
        holidays=holidays,
    )


@dataclass(frozen=True)
class LoadedRules:
    rules: Rules
    row: RuleSet | None


def rules_for(
    db: Session, company_id: int, override_id: int | None, day: date, tz: str
) -> LoadedRules:
    """Schedule override, else the company version in force at the end of the day."""
    row = db.get(RuleSet, override_id) if override_id is not None else None
    if row is None:
        end_of_day = datetime.combine(day + timedelta(days=1), time(0), tzinfo=ZoneInfo(tz))
        row = effective_rule_set(db, company_id, end_of_day)
    if row is None:
        return LoadedRules(Rules(), None)
    categories = tuple(
        Category(c.code, c.day_kind, c.band, c.premium_pct)  # type: ignore[arg-type]
        for c in db.scalars(
            select(PremiumCategory)
            .where(PremiumCategory.rule_set_id == row.id)
            .order_by(PremiumCategory.id)
        )
    )
    params = {f: getattr(row, f) for f in RULE_FIELDS}
    return LoadedRules(
        Rules(rule_set_id=row.id, version=row.version, categories=categories, **params), row
    )


def punches_between(db: Session, employee_id: int, start: datetime, end: datetime) -> list[Punch]:
    stmt = select(Punch).where(
        Punch.employee_id == employee_id, Punch.event_time >= start, Punch.event_time < end
    )
    return list(db.scalars(stmt.order_by(Punch.event_time, Punch.id)))


def engine_punch(p: Punch) -> EnginePunch:
    flags = tuple(p.anomaly_code.split(",")) if p.anomaly_code else ()
    return EnginePunch(p.id, p.punch_type, p.event_time, flags)  # type: ignore[arg-type]
