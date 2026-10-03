"""Planning use cases (DE-API-03): schedules and their days, schedule assignments,
exceptions, absences and holidays.

Nothing is hard-deleted: exceptions, absences and holidays are deactivated, assignments
are ended. Every change is audited and enqueues the attendance days it may affect
(FR-CAL-07). Replacing a schedule's days bumps its version (FR-PLN-07).
"""

from datetime import date
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.db_errors import commit_or_conflict, flush_or_conflict
from app.core.deps import Principal
from app.core.errors import ApiError, not_found
from app.core.scope import get_visible, resolve_company_id
from app.core.timeutil import today_local
from app.modules.attendance import planner
from app.modules.audit import service as audit
from app.modules.org.models import Company, Employee, Site, Team
from app.modules.planning import schemas as s
from app.modules.planning.models import (
    Absence,
    Holiday,
    Schedule,
    ScheduleAssignment,
    ScheduleDay,
    ScheduleException,
)
from app.modules.rules.models import RuleSet


def _invalid(code: str, title: str) -> ApiError:
    return ApiError(422, code, title)


def _company(db: Session, company_id: int) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise _invalid("INVALID_COMPANY", "Company not found")
    if not company.active:
        raise _invalid("INACTIVE_COMPANY", "Company is inactive")
    return company


def _in_company[T](db: Session, model: type[T], obj_id: int, company_id: int, code: str) -> T:
    obj = db.get(model, obj_id)
    if obj is None or obj.company_id != company_id:  # type: ignore[attr-defined]
        raise _invalid(code, f"{model.__name__} not found in this company")
    return obj


def _update(
    db: Session, p: Principal, obj: Any, entity: str, changes: dict[str, Any], company_id: int
) -> dict[str, Any]:
    before = audit.snapshot(obj)
    for key, value in changes.items():
        setattr(obj, key, value)
    flush_or_conflict(db)
    audit.record(
        db, p, entity, obj.id, "UPDATE", before, audit.snapshot(obj), company_id=company_id
    )
    return before


def _set_active(
    db: Session, p: Principal, obj: Any, entity: str, active: bool, company_id: int
) -> bool:
    if obj.active == active:
        return False
    obj.active = active
    flush_or_conflict(db)
    audit.record(
        db, p, entity, obj.id, "ACTIVATE" if active else "DEACTIVATE", company_id=company_id
    )
    return True


# --- Schedules ----------------------------------------------------------------


def days_of(db: Session, schedule_id: int) -> list[ScheduleDay]:
    stmt = select(ScheduleDay).where(ScheduleDay.schedule_id == schedule_id)
    return list(
        db.scalars(stmt.order_by(ScheduleDay.weekday, ScheduleDay.rotation_index, ScheduleDay.id))
    )


def schedule_out(db: Session, schedule: Schedule) -> s.ScheduleOut:
    out = s.ScheduleOut.model_validate(schedule)
    out.days = [s.ScheduleDayOut.model_validate(d) for d in days_of(db, schedule.id)]
    return out


def _check_rule_set(db: Session, rule_set_id: int | None, company_id: int) -> None:
    if rule_set_id is not None:
        _in_company(db, RuleSet, rule_set_id, company_id, "INVALID_RULE_SET")


def _add_days(db: Session, schedule: Schedule, days: list[s.ScheduleDayIn]) -> None:
    for d in days:
        db.add(ScheduleDay(**d.model_dump(), schedule_id=schedule.id))


def create_schedule(db: Session, p: Principal, body: s.ScheduleCreate) -> Schedule:
    company_id = resolve_company_id(p, body.company_id)
    _company(db, company_id)
    _check_rule_set(db, body.rule_set_id, company_id)
    schedule = Schedule(**body.model_dump(exclude={"company_id", "days"}), company_id=company_id)
    db.add(schedule)
    flush_or_conflict(db)
    _add_days(db, schedule, body.days)
    flush_or_conflict(db)
    audit.record(
        db,
        p,
        "schedule",
        schedule.id,
        "CREATE",
        new=audit.snapshot(schedule) | {"days": [d.model_dump(mode="json") for d in body.days]},
        company_id=company_id,
    )
    commit_or_conflict(db)
    return schedule


def update_schedule(
    db: Session, p: Principal, schedule_id: int, body: s.ScheduleUpdate
) -> Schedule:
    schedule = get_visible(db, p, Schedule, schedule_id)
    changes = body.model_dump(exclude_unset=True)
    if "rule_set_id" in changes:
        _check_rule_set(db, changes["rule_set_id"], schedule.company_id)
    before = _update(db, p, schedule, "schedule", changes, schedule.company_id)
    if before.get("rule_set_id") != schedule.rule_set_id:
        _enqueue_schedule(db, schedule, "schedule rule set changed")
    commit_or_conflict(db)
    return schedule


def set_schedule_active(db: Session, p: Principal, schedule_id: int, active: bool) -> Schedule:
    schedule = get_visible(db, p, Schedule, schedule_id)
    _set_active(db, p, schedule, "schedule", active, schedule.company_id)
    commit_or_conflict(db)
    return schedule


def replace_days(
    db: Session, p: Principal, schedule_id: int, days: list[s.ScheduleDayIn]
) -> Schedule:
    schedule = get_visible(db, p, Schedule, schedule_id)
    try:
        s.check_days(schedule.schedule_type, schedule.rotation_slots, days)
    except ValueError as exc:
        raise _invalid("INVALID_SCHEDULE_DAYS", str(exc)) from exc
    before = [audit.snapshot(d) for d in days_of(db, schedule.id)]
    # Days are configuration owned by the schedule; the old grid is kept in the audit log.
    db.execute(delete(ScheduleDay).where(ScheduleDay.schedule_id == schedule.id))
    _add_days(db, schedule, days)
    schedule.version += 1
    flush_or_conflict(db)
    audit.record(
        db,
        p,
        "schedule",
        schedule.id,
        "UPDATE_DAYS",
        old={"version": schedule.version - 1, "days": before},
        new={"version": schedule.version, "days": [d.model_dump(mode="json") for d in days]},
        company_id=schedule.company_id,
    )
    _enqueue_schedule(db, schedule, "schedule days changed")
    commit_or_conflict(db)
    return schedule


def _enqueue_schedule(db: Session, schedule: Schedule, reason: str) -> None:
    planner.enqueue_schedule(db, schedule.id, reason)


# --- Schedule assignments -------------------------------------------------------


def _target_name(db: Session, target_type: str, target_id: int) -> str:
    if target_type == "EMPLOYEE":
        emp = db.get(Employee, target_id)
        return f"{emp.last_name} {emp.first_name}" if emp else ""
    group = db.get(Team, target_id) if target_type == "TEAM" else db.get(Site, target_id)
    return group.name if group else ""


def assignment_out(db: Session, a: ScheduleAssignment) -> s.ScheduleAssignmentOut:
    schedule = db.get(Schedule, a.schedule_id)
    return s.ScheduleAssignmentOut(
        id=a.id,
        schedule_id=a.schedule_id,
        schedule_name=schedule.name if schedule else "",
        target_type=a.target_type,
        target_id=a.target_id,
        target_name=_target_name(db, a.target_type, a.target_id),
        valid_from=a.valid_from,
        valid_to=a.valid_to,
        rotation_anchor=a.rotation_anchor,
    )


def _check_target(db: Session, target_type: str, target_id: int, company_id: int) -> None:
    model: Any = {"EMPLOYEE": Employee, "TEAM": Team, "SITE": Site}[target_type]
    _in_company(db, model, target_id, company_id, "INVALID_TARGET")


def _visible_assignment(db: Session, p: Principal, assignment_id: int) -> ScheduleAssignment:
    a = db.get(ScheduleAssignment, assignment_id)
    if a is None:
        raise not_found("ScheduleAssignment")
    get_visible(db, p, Schedule, a.schedule_id)
    return a


def create_assignment(
    db: Session, p: Principal, body: s.ScheduleAssignmentCreate
) -> s.ScheduleAssignmentOut:
    schedule = get_visible(db, p, Schedule, body.schedule_id)
    if not schedule.active:
        raise _invalid("INACTIVE_SCHEDULE", "Schedule is inactive")
    _check_target(db, body.target_type, body.target_id, schedule.company_id)
    a = ScheduleAssignment(**body.model_dump())
    if schedule.schedule_type == "SHIFT" and a.rotation_anchor is None:
        a.rotation_anchor = a.valid_from
    db.add(a)
    flush_or_conflict(db)
    audit.record(
        db,
        p,
        "schedule_assignment",
        a.id,
        "CREATE",
        new=audit.snapshot(a),
        company_id=schedule.company_id,
    )
    employees = planner.employees_of_target(
        a.target_type, a.target_id, a.valid_from, a.valid_to or today_local()
    )
    planner.enqueue(db, employees, a.valid_from, a.valid_to, "schedule assigned")
    commit_or_conflict(db)
    return assignment_out(db, a)


def update_assignment(
    db: Session, p: Principal, assignment_id: int, body: s.ScheduleAssignmentUpdate
) -> s.ScheduleAssignmentOut:
    a = _visible_assignment(db, p, assignment_id)
    schedule = db.get(Schedule, a.schedule_id)
    assert schedule is not None
    if body.valid_to is not None and body.valid_to < a.valid_from:
        raise _invalid("INVALID_PERIOD", "valid_to must be on or after valid_from")
    old_to = a.valid_to
    _update(db, p, a, "schedule_assignment", {"valid_to": body.valid_to}, schedule.company_id)
    # Days between the old and the new end date change schedule.
    ends = [d for d in (old_to, body.valid_to) if d is not None]
    changed_from = min(ends) if ends else a.valid_from
    employees = planner.employees_of_target(a.target_type, a.target_id, changed_from, today_local())
    planner.enqueue(db, employees, changed_from, None, "schedule assignment ended")
    commit_or_conflict(db)
    return assignment_out(db, a)


# --- Exceptions -----------------------------------------------------------------


def _exception_employees(ex: ScheduleException) -> Any:
    if ex.employee_id is not None:
        return [ex.employee_id]
    assert ex.team_id is not None
    return planner.employees_of_team(ex.team_id, ex.day, ex.day)


def create_exception(
    db: Session, p: Principal, body: s.ScheduleExceptionCreate
) -> ScheduleException:
    if body.employee_id is not None:
        emp = get_visible(db, p, Employee, body.employee_id)
        company_id = emp.company_id
    else:
        assert body.team_id is not None
        company_id = get_visible(db, p, Team, body.team_id).company_id
    ex = ScheduleException(**body.model_dump(), company_id=company_id)
    db.add(ex)
    flush_or_conflict(db)
    audit.record(
        db, p, "schedule_exception", ex.id, "CREATE", new=audit.snapshot(ex), company_id=company_id
    )
    planner.enqueue(db, _exception_employees(ex), ex.day, ex.day, "schedule exception")
    commit_or_conflict(db)
    return ex


def update_exception(
    db: Session, p: Principal, exception_id: int, body: s.ScheduleExceptionUpdate
) -> ScheduleException:
    ex = get_visible(db, p, ScheduleException, exception_id)
    _update(db, p, ex, "schedule_exception", body.model_dump(exclude_unset=True), ex.company_id)
    if ex.working and (ex.start_time is None or ex.end_time is None):
        raise _invalid("INVALID_EXCEPTION", "A working exception needs start_time and end_time")
    planner.enqueue(db, _exception_employees(ex), ex.day, ex.day, "schedule exception")
    commit_or_conflict(db)
    return ex


def set_exception_active(
    db: Session, p: Principal, exception_id: int, active: bool
) -> ScheduleException:
    ex = get_visible(db, p, ScheduleException, exception_id)
    if _set_active(db, p, ex, "schedule_exception", active, ex.company_id):
        planner.enqueue(db, _exception_employees(ex), ex.day, ex.day, "schedule exception")
    commit_or_conflict(db)
    return ex


# --- Absences -------------------------------------------------------------------


def create_absence(db: Session, p: Principal, body: s.AbsenceCreate) -> Absence:
    emp = get_visible(db, p, Employee, body.employee_id)
    absence = Absence(**body.model_dump(), company_id=emp.company_id)
    db.add(absence)
    flush_or_conflict(db)
    audit.record(
        db,
        p,
        "absence",
        absence.id,
        "CREATE",
        new=audit.snapshot(absence),
        company_id=emp.company_id,
    )
    planner.enqueue(db, [emp.id], absence.date_from, absence.date_to, "absence")
    commit_or_conflict(db)
    return absence


def update_absence(db: Session, p: Principal, absence_id: int, body: s.AbsenceUpdate) -> Absence:
    absence = get_visible(db, p, Absence, absence_id)
    before = _update(
        db, p, absence, "absence", body.model_dump(exclude_unset=True), absence.company_id
    )
    if absence.date_to < absence.date_from:
        raise _invalid("INVALID_PERIOD", "date_to must be on or after date_from")
    date_from = min(absence.date_from, date.fromisoformat(before["date_from"]))
    date_to = max(absence.date_to, date.fromisoformat(before["date_to"]))
    planner.enqueue(db, [absence.employee_id], date_from, date_to, "absence")
    commit_or_conflict(db)
    return absence


def set_absence_active(db: Session, p: Principal, absence_id: int, active: bool) -> Absence:
    absence = get_visible(db, p, Absence, absence_id)
    if _set_active(db, p, absence, "absence", active, absence.company_id):
        planner.enqueue(db, [absence.employee_id], absence.date_from, absence.date_to, "absence")
    commit_or_conflict(db)
    return absence


# --- Holidays -------------------------------------------------------------------


def _enqueue_holiday(db: Session, holiday: Holiday, *days: date) -> None:
    employees = planner.employees_of_company(holiday.company_id)
    for day in days:
        planner.enqueue(db, employees, day, day, "holiday")


def create_holiday(db: Session, p: Principal, body: s.HolidayCreate) -> Holiday:
    company_id = resolve_company_id(p, body.company_id)
    _company(db, company_id)
    holiday = Holiday(**body.model_dump(exclude={"company_id"}), company_id=company_id)
    db.add(holiday)
    flush_or_conflict(db)
    audit.record(
        db, p, "holiday", holiday.id, "CREATE", new=audit.snapshot(holiday), company_id=company_id
    )
    _enqueue_holiday(db, holiday, holiday.day)
    commit_or_conflict(db)
    return holiday


def update_holiday(db: Session, p: Principal, holiday_id: int, body: s.HolidayUpdate) -> Holiday:
    holiday = get_visible(db, p, Holiday, holiday_id)
    before = _update(
        db, p, holiday, "holiday", body.model_dump(exclude_unset=True), holiday.company_id
    )
    _enqueue_holiday(db, holiday, date.fromisoformat(before["day"]), holiday.day)
    commit_or_conflict(db)
    return holiday


def set_holiday_active(db: Session, p: Principal, holiday_id: int, active: bool) -> Holiday:
    holiday = get_visible(db, p, Holiday, holiday_id)
    if _set_active(db, p, holiday, "holiday", active, holiday.company_id):
        _enqueue_holiday(db, holiday, holiday.day)
    commit_or_conflict(db)
    return holiday


def copy_holidays(db: Session, p: Principal, body: s.HolidayCopy) -> list[Holiday]:
    company_id = resolve_company_id(p, body.company_id)
    _company(db, company_id)
    existing = set(
        db.scalars(
            select(Holiday.day).where(
                Holiday.company_id == company_id,
                Holiday.day.between(date(body.to_year, 1, 1), date(body.to_year, 12, 31)),
            )
        )
    )
    created: list[Holiday] = []
    for src in db.scalars(
        select(Holiday)
        .where(
            Holiday.company_id == company_id,
            Holiday.active,
            Holiday.day.between(date(body.from_year, 1, 1), date(body.from_year, 12, 31)),
        )
        .order_by(Holiday.day)
    ):
        try:
            day = src.day.replace(year=body.to_year)
        except ValueError:  # 29 February
            continue
        if day in existing:
            continue
        holiday = Holiday(company_id=company_id, day=day, label=src.label)
        db.add(holiday)
        created.append(holiday)
    flush_or_conflict(db)
    for holiday in created:
        audit.record(
            db,
            p,
            "holiday",
            holiday.id,
            "CREATE",
            new=audit.snapshot(holiday),
            reason=f"Copied from {body.from_year}",
            company_id=company_id,
        )
        _enqueue_holiday(db, holiday, holiday.day)
    commit_or_conflict(db)
    return created
