"""Recalculation planner (FR-CAL-07, DE-JOB-02).

A change to an input (schedule, assignment, exception, absence, holiday, rule set)
enqueues the (employee, date) pairs it may affect. The queue is drained inline for small
batches and by the worker every minute. Only past and current days inside the
recalculation horizon are enqueued, and never days of a locked month (FR-CAL-11).
"""

from datetime import date, timedelta
from typing import Any

from sqlalchemy import Date, and_, cast, exists, func, literal, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.timeutil import today_local
from app.modules.attendance.models import PeriodLock, RecalcQueue
from app.modules.org.models import Assignment, Employee, Site, TeamMember
from app.modules.planning.models import ScheduleAssignment

# Older days are only recalculated on an explicit request (POST /attendance/recalculate).
HORIZON_DAYS = 62


def _overlaps(model: Any, date_from: date, date_to: date) -> Any:
    return and_(
        model.valid_from <= date_to, or_(model.valid_to.is_(None), model.valid_to >= date_from)
    )


def employees_of_company(company_id: int) -> Any:
    return select(Employee.id).where(Employee.company_id == company_id, Employee.active)


def employees_of_team(team_id: int, date_from: date, date_to: date) -> Any:
    return select(TeamMember.employee_id).where(
        TeamMember.team_id == team_id, _overlaps(TeamMember, date_from, date_to)
    )


def employees_of_site(site_id: int, date_from: date, date_to: date) -> Any:
    return select(Assignment.employee_id).where(
        Assignment.site_id == site_id, _overlaps(Assignment, date_from, date_to)
    )


def employees_of_target(target_type: str, target_id: int, date_from: date, date_to: date) -> Any:
    if target_type == "EMPLOYEE":
        return select(literal(target_id))
    if target_type == "TEAM":
        return employees_of_team(target_id, date_from, date_to)
    return employees_of_site(target_id, date_from, date_to)


def enqueue_schedule(db: Session, schedule_id: int, reason: str) -> None:
    """Enqueues the days that may use this schedule: each assignment over its own
    period, and the employees of sites that use it as their default."""
    today = today_local()
    for a in db.scalars(
        select(ScheduleAssignment).where(
            ScheduleAssignment.schedule_id == schedule_id, ScheduleAssignment.valid_from <= today
        )
    ):
        end = a.valid_to or today
        employees = employees_of_target(a.target_type, a.target_id, a.valid_from, end)
        enqueue(db, employees, a.valid_from, a.valid_to, reason)
    for site_id in db.scalars(select(Site.id).where(Site.default_schedule_id == schedule_id)):
        start = today - timedelta(days=HORIZON_DAYS)
        enqueue(db, employees_of_site(site_id, start, today), start, today, reason)


def enqueue(
    db: Session,
    employee_ids: Any,
    date_from: date,
    date_to: date | None,
    reason: str,
    *,
    horizon: bool = True,
) -> int:
    """Adds (employee, day) pairs to the queue, deduplicated, in the caller's transaction;
    returns how many were added.

    `employee_ids` is a list of ids or a one-column select; None means nobody.
    """
    if employee_ids is None:
        return 0
    today = today_local()
    date_to = min(date_to or today, today)
    if horizon:
        date_from = max(date_from, today - timedelta(days=HORIZON_DAYS))
    if date_from > date_to:
        return 0
    if isinstance(employee_ids, list):
        if not employee_ids:
            return 0
        employee_ids = select(Employee.id).where(Employee.id.in_(employee_ids))
    emp = employee_ids.subquery()
    day = (
        func.generate_series(date_from, date_to, timedelta(days=1))
        .table_valued("value")
        .render_derived()
    )
    work_date = cast(day.c.value, Date)
    rows = (
        select(emp.c[0], work_date, literal(reason))
        .select_from(emp)
        .join(Employee, Employee.id == emp.c[0])
        .join(day, literal(True))
        .where(
            ~exists().where(
                PeriodLock.company_id == Employee.company_id,
                PeriodLock.month == cast(func.date_trunc("month", day.c.value), Date),
            )
        )
    )
    stmt = insert(RecalcQueue).from_select(["employee_id", "work_date", "reason"], rows)
    stmt = stmt.on_conflict_do_nothing(constraint="uq_recalc_queue_employee_date")
    return len(db.execute(stmt.returning(RecalcQueue.id)).all())
