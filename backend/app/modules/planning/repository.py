"""Planning queries. Every list query goes through `scope_filter` (DE-SEC-03)."""

from datetime import date
from typing import Any

from sqlalchemy import Select, or_, select

from app.core.deps import Principal
from app.core.scope import scope_filter
from app.modules.planning.models import (
    Absence,
    Holiday,
    Schedule,
    ScheduleAssignment,
    ScheduleException,
)


def schedules(
    p: Principal,
    *,
    company_id: int | None,
    schedule_type: str | None,
    active: bool | None,
    q: str | None,
) -> Select[Any]:
    stmt = scope_filter(select(Schedule), p, Schedule)
    if company_id is not None:
        stmt = stmt.where(Schedule.company_id == company_id)
    if schedule_type:
        stmt = stmt.where(Schedule.schedule_type == schedule_type)
    if active is not None:
        stmt = stmt.where(Schedule.active == active)
    if q:
        stmt = stmt.where(Schedule.name.ilike(f"%{q.replace('%', r'\%').replace('_', r'\_')}%"))
    return stmt.order_by(Schedule.name)


def schedule_assignments(
    p: Principal,
    *,
    schedule_id: int | None,
    target_type: str | None,
    target_id: int | None,
    on: date | None,
) -> Select[Any]:
    visible = scope_filter(select(Schedule.id), p, Schedule)
    stmt = select(ScheduleAssignment).where(ScheduleAssignment.schedule_id.in_(visible))
    if schedule_id is not None:
        stmt = stmt.where(ScheduleAssignment.schedule_id == schedule_id)
    if target_type:
        stmt = stmt.where(ScheduleAssignment.target_type == target_type)
    if target_id is not None:
        stmt = stmt.where(ScheduleAssignment.target_id == target_id)
    if on is not None:
        stmt = stmt.where(
            ScheduleAssignment.valid_from <= on,
            or_(ScheduleAssignment.valid_to.is_(None), ScheduleAssignment.valid_to >= on),
        )
    return stmt.order_by(ScheduleAssignment.valid_from.desc(), ScheduleAssignment.id)


def exceptions(
    p: Principal,
    *,
    employee_id: int | None,
    team_id: int | None,
    date_from: date | None,
    date_to: date | None,
    active: bool | None,
) -> Select[Any]:
    stmt = scope_filter(select(ScheduleException), p, ScheduleException)
    if employee_id is not None:
        stmt = stmt.where(ScheduleException.employee_id == employee_id)
    if team_id is not None:
        stmt = stmt.where(ScheduleException.team_id == team_id)
    if date_from is not None:
        stmt = stmt.where(ScheduleException.day >= date_from)
    if date_to is not None:
        stmt = stmt.where(ScheduleException.day <= date_to)
    if active is not None:
        stmt = stmt.where(ScheduleException.active == active)
    return stmt.order_by(ScheduleException.day.desc(), ScheduleException.id)


def absences(
    p: Principal,
    *,
    employee_id: int | None,
    date_from: date | None,
    date_to: date | None,
    active: bool | None,
) -> Select[Any]:
    stmt = scope_filter(select(Absence), p, Absence)
    if employee_id is not None:
        stmt = stmt.where(Absence.employee_id == employee_id)
    if date_from is not None:
        stmt = stmt.where(Absence.date_to >= date_from)
    if date_to is not None:
        stmt = stmt.where(Absence.date_from <= date_to)
    if active is not None:
        stmt = stmt.where(Absence.active == active)
    return stmt.order_by(Absence.date_from.desc(), Absence.id)


def holidays(
    p: Principal, *, company_id: int | None, year: int | None, active: bool | None
) -> Select[Any]:
    stmt = scope_filter(select(Holiday), p, Holiday)
    if company_id is not None:
        stmt = stmt.where(Holiday.company_id == company_id)
    if year is not None:
        stmt = stmt.where(Holiday.day.between(date(year, 1, 1), date(year, 12, 31)))
    if active is not None:
        stmt = stmt.where(Holiday.active == active)
    return stmt.order_by(Holiday.day)
