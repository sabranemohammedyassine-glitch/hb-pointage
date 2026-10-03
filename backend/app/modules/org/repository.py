"""Org queries. Every list query goes through `scope_filter` (DE-SEC-03)."""

from datetime import date
from typing import Any

from sqlalchemy import Select, and_, exists, or_, select
from sqlalchemy.orm import Session

from app.core.deps import Principal
from app.core.scope import scope_filter
from app.modules.org.models import (
    AppUser,
    Assignment,
    Company,
    Employee,
    Site,
    Team,
    TeamMember,
    UserScope,
)


def valid_on(model: Any, day: date) -> Any:
    return and_(model.valid_from <= day, or_(model.valid_to.is_(None), model.valid_to >= day))


def _ilike(q: str) -> str:
    return f"%{q.replace('%', r'\%').replace('_', r'\_')}%"


def companies(p: Principal, *, active: bool | None, q: str | None) -> Select[Any]:
    stmt = scope_filter(select(Company), p, Company)
    if active is not None:
        stmt = stmt.where(Company.active == active)
    if q:
        stmt = stmt.where(Company.name.ilike(_ilike(q)))
    return stmt.order_by(Company.name)


def sites(
    p: Principal, *, company_id: int | None, active: bool | None, q: str | None, city: str | None
) -> Select[Any]:
    stmt = scope_filter(select(Site), p, Site)
    if company_id is not None:
        stmt = stmt.where(Site.company_id == company_id)
    if active is not None:
        stmt = stmt.where(Site.active == active)
    if city:
        stmt = stmt.where(Site.city.ilike(_ilike(city)))
    if q:
        stmt = stmt.where(Site.name.ilike(_ilike(q)))
    return stmt.order_by(Site.name)


def employees(
    p: Principal,
    *,
    company_id: int | None,
    site_id: int | None,
    team_id: int | None,
    department: str | None,
    active: bool | None,
    q: str | None,
    day: date,
) -> Select[Any]:
    stmt = scope_filter(select(Employee), p, Employee)
    if company_id is not None:
        stmt = stmt.where(Employee.company_id == company_id)
    if site_id is not None:
        stmt = stmt.where(
            exists().where(
                Assignment.employee_id == Employee.id,
                Assignment.site_id == site_id,
                valid_on(Assignment, day),
            )
        )
    if team_id is not None:
        stmt = stmt.where(
            exists().where(
                TeamMember.employee_id == Employee.id,
                TeamMember.team_id == team_id,
                valid_on(TeamMember, day),
            )
        )
    if department:
        stmt = stmt.where(Employee.department.ilike(_ilike(department)))
    if active is not None:
        stmt = stmt.where(Employee.active == active)
    if q:
        like = _ilike(q)
        stmt = stmt.where(
            or_(
                Employee.matricule.ilike(like),
                Employee.last_name.ilike(like),
                Employee.first_name.ilike(like),
            )
        )
    return stmt.order_by(Employee.last_name, Employee.first_name)


def teams(
    p: Principal, *, company_id: int | None, site_id: int | None, active: bool | None
) -> Select[Any]:
    stmt = scope_filter(select(Team), p, Team)
    if company_id is not None:
        stmt = stmt.where(Team.company_id == company_id)
    if site_id is not None:
        stmt = stmt.where(Team.site_id == site_id)
    if active is not None:
        stmt = stmt.where(Team.active == active)
    return stmt.order_by(Team.name)


def users(
    p: Principal, *, company_id: int | None, active: bool | None, q: str | None
) -> Select[Any]:
    stmt = select(AppUser)
    if not p.is_super_admin:
        stmt = stmt.where(AppUser.company_id == p.company_id)
    if company_id is not None:
        stmt = stmt.where(AppUser.company_id == company_id)
    if active is not None:
        stmt = stmt.where(AppUser.active == active)
    if q:
        like = _ilike(q)
        stmt = stmt.where(or_(AppUser.email.ilike(like), AppUser.full_name.ilike(like)))
    return stmt.order_by(AppUser.full_name)


def principal_sites(db: Session, employee_ids: list[int], day: date) -> dict[int, tuple[int, str]]:
    """Principal site of each employee on `day`, else the next upcoming one (new hires).

    Returns {employee_id: (site_id, site_name)}.
    """
    if not employee_ids:
        return {}
    rows = db.execute(
        select(Assignment.employee_id, Site.id, Site.name)
        .join(Site, Site.id == Assignment.site_id)
        .where(
            Assignment.employee_id.in_(employee_ids),
            Assignment.kind == "PRINCIPAL",
            or_(Assignment.valid_to.is_(None), Assignment.valid_to >= day),
        )
        # Principal periods never overlap, so the earliest one still running is the answer.
        .order_by(Assignment.employee_id, Assignment.valid_from.desc())
    )
    # Descending order: the last row seen per employee is the earliest remaining period.
    return {emp_id: (site_id, name) for emp_id, site_id, name in rows}


def assignments_of(db: Session, employee_id: int) -> list[tuple[Assignment, str]]:
    rows = db.execute(
        select(Assignment, Site.name)
        .join(Site, Site.id == Assignment.site_id)
        .where(Assignment.employee_id == employee_id)
        .order_by(Assignment.valid_from.desc())
    )
    return [(a, name) for a, name in rows.tuples()]


def members_of(db: Session, team_id: int) -> list[tuple[TeamMember, Employee]]:
    rows = db.execute(
        select(TeamMember, Employee)
        .join(Employee, Employee.id == TeamMember.employee_id)
        .where(TeamMember.team_id == team_id)
        .order_by(Employee.last_name, TeamMember.valid_from.desc())
    )
    return list(rows.tuples())


def scopes_of(db: Session, user_id: int) -> list[UserScope]:
    return list(
        db.scalars(
            select(UserScope)
            .where(UserScope.user_id == user_id)
            .order_by(UserScope.scope_type, UserScope.scope_id)
        )
    )
