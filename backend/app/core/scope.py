"""Data scoping, applied in the repository layer so no query can bypass it (DE-SEC-03).

- Every principal except the Super-Admin is limited to its own company (FR-AUT-04).
- A Manager (without an HR/Admin role) is further limited to the sites and teams in
  its `user_scope`, and to the employees currently assigned to them.
"""

from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, Select, and_, exists, false, or_, select
from sqlalchemy.orm import Session

from app.core.deps import Principal
from app.core.errors import ApiError, forbidden, not_found
from app.core.timeutil import today_local
from app.modules.attendance.models import AttendanceDay
from app.modules.org.models import AppUser, Assignment, Company, Employee, Site, Team, TeamMember
from app.modules.planning.models import Absence, Holiday, Schedule, ScheduleException
from app.modules.punch.models import Punch, RejectedPunchAttempt
from app.modules.rules.models import RuleSet

_COMPANY_WIDE: tuple[Any, ...] = (Schedule, RuleSet, Holiday)
_EMPLOYEE_BOUND: tuple[Any, ...] = (
    Absence,
    ScheduleException,
    AttendanceDay,
    Punch,
    RejectedPunchAttempt,
)


def _valid_on(model: Any, day: date) -> ColumnElement[bool]:
    return and_(model.valid_from <= day, or_(model.valid_to.is_(None), model.valid_to >= day))


def _company_clause(principal: Principal, model: Any) -> ColumnElement[bool] | None:
    if principal.is_super_admin:
        return None
    if model is Company:
        return Company.id == principal.company_id
    if not hasattr(model, "company_id"):
        # Days and punches carry no company_id: restrict through their employee.
        by_employee: ColumnElement[bool] = model.employee_id.in_(
            select(Employee.id).where(Employee.company_id == principal.company_id)
        )
        return by_employee
    by_company: ColumnElement[bool] = model.company_id == principal.company_id
    return by_company


def _manager_clause(principal: Principal, model: Any) -> ColumnElement[bool] | None:
    if not principal.manager_scoped:
        return None
    sites, teams = principal.site_ids, principal.team_ids
    if model is Site:
        return Site.id.in_(sites) if sites else false()
    if model is Team:
        return or_(Team.id.in_(teams), Team.site_id.in_(sites)) if (sites or teams) else false()
    if model is Employee:
        return _employee_in_scope(principal)
    if model in _EMPLOYEE_BOUND:
        # Absences, exceptions, days, punches: visible when their employee is.
        in_scope: ColumnElement[bool] = model.employee_id.in_(
            select(Employee.id).where(_employee_in_scope(principal))
        )
        return in_scope
    if model in (Company, AppUser) or model in _COMPANY_WIDE:
        # Company already restricted; users are admin-only; schedules, rule sets and
        # holidays are company-wide reference data that Managers may read (SRS §10.1).
        return None
    raise ValueError(f"No manager scope rule for {model.__name__}")


def _employee_in_scope(principal: Principal) -> ColumnElement[bool]:
    sites, teams = principal.site_ids, principal.team_ids
    today = today_local()
    by_site = exists().where(
        Assignment.employee_id == Employee.id,
        Assignment.site_id.in_(sites),
        _valid_on(Assignment, today),
    )
    by_team = exists().where(
        TeamMember.employee_id == Employee.id,
        TeamMember.team_id.in_(teams),
        _valid_on(TeamMember, today),
    )
    return or_(by_site, by_team)


def scope_filter(stmt: Select[Any], principal: Principal, model: Any) -> Select[Any]:
    for clause in (_company_clause(principal, model), _manager_clause(principal, model)):
        if clause is not None:
            stmt = stmt.where(clause)
    return stmt


def get_visible[T](db: Session, principal: Principal, model: type[T], obj_id: int) -> T:
    """Loads one row the principal may see.

    Another company's rows are reported as 404 (their existence is not disclosed);
    rows of the principal's company outside a Manager's scope are 403 (T21).
    """
    stmt: Select[Any] = select(model).where(model.id == obj_id)  # type: ignore[attr-defined]
    company = _company_clause(principal, model)
    if company is not None:
        stmt = stmt.where(company)
    obj: T | None = db.scalar(stmt)
    if obj is None:
        raise not_found(model.__name__)
    manager = _manager_clause(principal, model)
    if manager is not None and db.scalar(stmt.where(manager)) is None:
        raise forbidden("Outside your scope")
    return obj


def resolve_company_id(principal: Principal, requested: int | None) -> int:
    """Company for a new record: the Super-Admin must name it; others get their own."""
    if principal.is_super_admin:
        if requested is None:
            raise ApiError(422, "COMPANY_REQUIRED", "company_id is required")
        return requested
    if requested is not None and requested != principal.company_id:
        raise forbidden("Cannot write to another company")
    assert principal.company_id is not None
    return principal.company_id
