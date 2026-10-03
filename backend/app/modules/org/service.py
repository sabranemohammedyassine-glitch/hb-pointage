"""Organisation use cases (DE-API-02): companies, sites, employees, assignments, teams, users.

Nothing is ever hard-deleted (FR-ORG-08): records are deactivated instead, and each change
is written to the audit log in the same transaction.
"""

from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.db_errors import commit_or_conflict, flush_or_conflict
from app.core.deps import SUPER_ADMIN, Principal
from app.core.errors import ApiError, forbidden, not_found
from app.core.scope import get_visible, resolve_company_id
from app.core.security import generate_pin, hash_secret
from app.core.timeutil import today_local
from app.modules.audit import service as audit
from app.modules.auth import repository as auth_repo
from app.modules.org import repository as repo
from app.modules.org import schemas as s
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


def _apply(obj: Any, changes: dict[str, Any]) -> None:
    for key, value in changes.items():
        setattr(obj, key, value)


def _update(
    db: Session,
    p: Principal,
    obj: Any,
    entity: str,
    changes: dict[str, Any],
    company_id: int | None,
) -> None:
    before = audit.snapshot(obj)
    _apply(obj, changes)
    flush_or_conflict(db)
    audit.record(
        db, p, entity, obj.id, "UPDATE", before, audit.snapshot(obj), company_id=company_id
    )
    commit_or_conflict(db)


def _set_active(
    db: Session, p: Principal, obj: Any, entity: str, active: bool, company_id: int | None
) -> None:
    if obj.active == active:
        return
    obj.active = active
    audit.record(
        db, p, entity, obj.id, "ACTIVATE" if active else "DEACTIVATE", company_id=company_id
    )


def _site_in_company(db: Session, company_id: int, site_id: int) -> Site:
    site = db.get(Site, site_id)
    if site is None or site.company_id != company_id:
        raise ApiError(422, "INVALID_SITE", "Site not found in this company")
    if not site.active:
        raise ApiError(422, "INACTIVE_SITE", "Site is inactive")
    return site


def _employee_in_company(db: Session, company_id: int, employee_id: int) -> Employee:
    emp = db.get(Employee, employee_id)
    if emp is None or emp.company_id != company_id:
        raise ApiError(422, "INVALID_EMPLOYEE", "Employee not found in this company")
    return emp


def _company_active(db: Session, company_id: int) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise ApiError(422, "INVALID_COMPANY", "Company not found")
    if not company.active:
        raise ApiError(422, "INACTIVE_COMPANY", "Company is inactive")
    return company


# --- Companies --------------------------------------------------------------


def create_company(db: Session, p: Principal, body: s.CompanyCreate) -> Company:
    company = Company(**body.model_dump())
    db.add(company)
    flush_or_conflict(db)
    audit.record(
        db, p, "company", company.id, "CREATE", new=audit.snapshot(company), company_id=company.id
    )
    commit_or_conflict(db)
    return company


def update_company(db: Session, p: Principal, company_id: int, body: s.CompanyUpdate) -> Company:
    company = get_visible(db, p, Company, company_id)
    _update(db, p, company, "company", body.model_dump(exclude_unset=True), company.id)
    return company


def set_company_active(db: Session, p: Principal, company_id: int, active: bool) -> Company:
    company = get_visible(db, p, Company, company_id)
    _set_active(db, p, company, "company", active, company.id)
    commit_or_conflict(db)
    return company


# --- Sites ------------------------------------------------------------------


def create_site(db: Session, p: Principal, body: s.SiteCreate) -> Site:
    company_id = resolve_company_id(p, body.company_id)
    _company_active(db, company_id)
    site = Site(**body.model_dump(exclude={"company_id"}), company_id=company_id)
    db.add(site)
    flush_or_conflict(db)
    audit.record(db, p, "site", site.id, "CREATE", new=audit.snapshot(site), company_id=company_id)
    commit_or_conflict(db)
    return site


def update_site(db: Session, p: Principal, site_id: int, body: s.SiteUpdate) -> Site:
    site = get_visible(db, p, Site, site_id)
    _update(db, p, site, "site", body.model_dump(exclude_unset=True), site.company_id)
    return site


def set_site_active(db: Session, p: Principal, site_id: int, active: bool) -> Site:
    site = get_visible(db, p, Site, site_id)
    _set_active(db, p, site, "site", active, site.company_id)
    commit_or_conflict(db)
    return site


# --- Employees --------------------------------------------------------------


def employee_out(db: Session, employees: list[Employee]) -> list[s.EmployeeOut]:
    principal = repo.principal_sites(db, [e.id for e in employees], today_local())
    out = []
    for e in employees:
        site = principal.get(e.id)
        out.append(
            s.EmployeeOut.model_validate(
                {
                    **{
                        k: getattr(e, k)
                        for k in s.EmployeeOut.model_fields
                        if k not in ("has_pin", "principal_site")
                    },
                    "has_pin": e.pin_hash is not None,
                    "principal_site": s.Ref(id=site[0], name=site[1]) if site else None,
                }
            )
        )
    return out


def create_employee(db: Session, p: Principal, body: s.EmployeeCreate) -> s.EmployeeCreated:
    company_id = resolve_company_id(p, body.company_id)
    _company_active(db, company_id)
    site = (
        _site_in_company(db, company_id, body.principal_site_id)
        if body.principal_site_id is not None
        else None
    )

    generated = None
    pin = body.pin
    if body.mobile_login and pin is None:
        pin = generated = generate_pin()
    fields = body.model_dump(exclude={"company_id", "pin", "principal_site_id", "principal_from"})
    emp = Employee(**fields, company_id=company_id, pin_hash=hash_secret(pin) if pin else None)
    db.add(emp)
    flush_or_conflict(db)
    audit.record(
        db, p, "employee", emp.id, "CREATE", new=audit.snapshot(emp), company_id=company_id
    )
    if site is not None:
        start = body.principal_from or body.hire_date or today_local()
        assignment = Assignment(
            employee_id=emp.id, site_id=site.id, kind="PRINCIPAL", valid_from=start
        )
        db.add(assignment)
        flush_or_conflict(db)
        audit.record(
            db,
            p,
            "assignment",
            assignment.id,
            "CREATE",
            new=audit.snapshot(assignment),
            company_id=company_id,
        )
    commit_or_conflict(db)
    out = employee_out(db, [emp])[0]
    return s.EmployeeCreated(**out.model_dump(), generated_pin=generated)


def update_employee(
    db: Session, p: Principal, employee_id: int, body: s.EmployeeUpdate
) -> Employee:
    emp = get_visible(db, p, Employee, employee_id)
    _update(db, p, emp, "employee", body.model_dump(exclude_unset=True), emp.company_id)
    return emp


def set_employee_active(db: Session, p: Principal, employee_id: int, active: bool) -> Employee:
    emp = get_visible(db, p, Employee, employee_id)
    _set_active(db, p, emp, "employee", active, emp.company_id)
    if not active:
        auth_repo.revoke_all(db, employee_id=emp.id)  # FR-AUT-06: sessions end now
    commit_or_conflict(db)
    return emp


def reset_credentials(
    db: Session, p: Principal, employee_id: int, body: s.CredentialsResetIn
) -> s.CredentialsOut:
    """FR-AUT-07: sets a new PIN (and optionally login) and ends existing sessions."""
    emp = get_visible(db, p, Employee, employee_id)
    login = body.mobile_login or emp.mobile_login
    if not login:
        raise ApiError(422, "MOBILE_LOGIN_REQUIRED", "Set a mobile login for this employee")
    pin = body.pin or generate_pin()
    emp.mobile_login = login
    emp.pin_hash = hash_secret(pin)
    auth_repo.revoke_all(db, employee_id=emp.id)
    audit.record(
        db,
        p,
        "employee",
        emp.id,
        "RESET_CREDENTIALS",
        new={"mobile_login": login},
        company_id=emp.company_id,
    )
    commit_or_conflict(db)
    return s.CredentialsOut(mobile_login=login, pin=pin)


# --- Assignments ------------------------------------------------------------


def list_assignments(db: Session, p: Principal, employee_id: int) -> list[s.AssignmentOut]:
    get_visible(db, p, Employee, employee_id)
    return [_assignment_out(a, name) for a, name in repo.assignments_of(db, employee_id)]


def _assignment_out(a: Assignment, site_name: str) -> s.AssignmentOut:
    return s.AssignmentOut(
        id=a.id,
        employee_id=a.employee_id,
        site_id=a.site_id,
        site_name=site_name,
        kind=a.kind,
        valid_from=a.valid_from,
        valid_to=a.valid_to,
    )


def create_assignment(
    db: Session, p: Principal, employee_id: int, body: s.AssignmentCreate
) -> s.AssignmentOut:
    emp = get_visible(db, p, Employee, employee_id)
    site = _site_in_company(db, emp.company_id, body.site_id)
    a = Assignment(employee_id=emp.id, **body.model_dump())
    db.add(a)
    flush_or_conflict(db)
    audit.record(
        db, p, "assignment", a.id, "CREATE", new=audit.snapshot(a), company_id=emp.company_id
    )
    commit_or_conflict(db)
    return _assignment_out(a, site.name)


def update_assignment(
    db: Session, p: Principal, employee_id: int, assignment_id: int, body: s.AssignmentUpdate
) -> s.AssignmentOut:
    emp = get_visible(db, p, Employee, employee_id)
    a = db.get(Assignment, assignment_id)
    if a is None or a.employee_id != emp.id:
        raise not_found("Assignment")
    if body.valid_to is not None and body.valid_to < a.valid_from:
        raise ApiError(422, "INVALID_PERIOD", "valid_to must be on or after valid_from")
    before = audit.snapshot(a)
    a.valid_to = body.valid_to
    flush_or_conflict(db)
    audit.record(
        db, p, "assignment", a.id, "UPDATE", before, audit.snapshot(a), company_id=emp.company_id
    )
    commit_or_conflict(db)
    site = db.get(Site, a.site_id)
    return _assignment_out(a, site.name if site else "")


# --- Teams ------------------------------------------------------------------


def create_team(db: Session, p: Principal, body: s.TeamCreate) -> Team:
    company_id = resolve_company_id(p, body.company_id)
    _company_active(db, company_id)
    if body.site_id is not None:
        _site_in_company(db, company_id, body.site_id)
    team = Team(company_id=company_id, name=body.name, site_id=body.site_id)
    db.add(team)
    flush_or_conflict(db)
    audit.record(db, p, "team", team.id, "CREATE", new=audit.snapshot(team), company_id=company_id)
    commit_or_conflict(db)
    return team


def update_team(db: Session, p: Principal, team_id: int, body: s.TeamUpdate) -> Team:
    team = get_visible(db, p, Team, team_id)
    changes = body.model_dump(exclude_unset=True)
    if changes.get("site_id") is not None:
        _site_in_company(db, team.company_id, changes["site_id"])
    _update(db, p, team, "team", changes, team.company_id)
    return team


def set_team_active(db: Session, p: Principal, team_id: int, active: bool) -> Team:
    team = get_visible(db, p, Team, team_id)
    _set_active(db, p, team, "team", active, team.company_id)
    commit_or_conflict(db)
    return team


def _member_out(m: TeamMember, e: Employee) -> s.MemberOut:
    return s.MemberOut(
        id=m.id,
        team_id=m.team_id,
        employee_id=e.id,
        matricule=e.matricule,
        employee_name=f"{e.last_name} {e.first_name}",
        valid_from=m.valid_from,
        valid_to=m.valid_to,
    )


def list_members(db: Session, p: Principal, team_id: int) -> list[s.MemberOut]:
    get_visible(db, p, Team, team_id)
    return [_member_out(m, e) for m, e in repo.members_of(db, team_id)]


def add_member(db: Session, p: Principal, team_id: int, body: s.MemberCreate) -> s.MemberOut:
    team = get_visible(db, p, Team, team_id)
    emp = _employee_in_company(db, team.company_id, body.employee_id)
    m = TeamMember(team_id=team.id, **body.model_dump())
    db.add(m)
    flush_or_conflict(db)
    audit.record(
        db, p, "team_member", m.id, "CREATE", new=audit.snapshot(m), company_id=team.company_id
    )
    commit_or_conflict(db)
    return _member_out(m, emp)


def update_member(
    db: Session, p: Principal, team_id: int, member_id: int, body: s.MemberUpdate
) -> s.MemberOut:
    team = get_visible(db, p, Team, team_id)
    m = db.get(TeamMember, member_id)
    if m is None or m.team_id != team.id:
        raise not_found("Team member")
    if body.valid_to is not None and body.valid_to < m.valid_from:
        raise ApiError(422, "INVALID_PERIOD", "valid_to must be on or after valid_from")
    before = audit.snapshot(m)
    m.valid_to = body.valid_to
    flush_or_conflict(db)
    audit.record(
        db, p, "team_member", m.id, "UPDATE", before, audit.snapshot(m), company_id=team.company_id
    )
    commit_or_conflict(db)
    emp = db.get(Employee, m.employee_id)
    assert emp is not None
    return _member_out(m, emp)


# --- Users and scopes -------------------------------------------------------


def _get_user(db: Session, p: Principal, user_id: int) -> AppUser:
    user = db.get(AppUser, user_id)
    if user is None or (not p.is_super_admin and user.company_id != p.company_id):
        raise not_found("User")
    if SUPER_ADMIN in user.roles and not p.is_super_admin:
        raise forbidden("Only a Super-Admin can manage Super-Admin accounts")
    return user


def _check_roles(p: Principal, roles: list[str], company_id: int | None) -> None:
    if SUPER_ADMIN in roles:
        if not p.is_super_admin:
            raise forbidden("Only a Super-Admin can grant SUPER_ADMIN")
        if roles != [SUPER_ADMIN] or company_id is not None:
            raise ApiError(
                422, "INVALID_ROLES", "SUPER_ADMIN is a platform role: no company, no other role"
            )


def get_user(db: Session, p: Principal, user_id: int) -> AppUser:
    return _get_user(db, p, user_id)


def create_user(db: Session, p: Principal, body: s.UserCreate) -> AppUser:
    roles: list[str] = sorted(set(body.roles))
    company_id = None if roles == [SUPER_ADMIN] else resolve_company_id(p, body.company_id)
    _check_roles(p, roles, company_id)
    if company_id is not None:
        _company_active(db, company_id)
        if body.employee_id is not None:
            _employee_in_company(db, company_id, body.employee_id)
    user = AppUser(
        company_id=company_id,
        email=body.email.lower(),
        full_name=body.full_name,
        password_hash=hash_secret(body.password),
        roles=roles,
        employee_id=body.employee_id,
    )
    db.add(user)
    flush_or_conflict(db)
    audit.record(
        db, p, "app_user", user.id, "CREATE", new=audit.snapshot(user), company_id=company_id
    )
    commit_or_conflict(db)
    return user


def update_user(db: Session, p: Principal, user_id: int, body: s.UserUpdate) -> AppUser:
    user = _get_user(db, p, user_id)
    changes = body.model_dump(exclude_unset=True)
    if "roles" in changes:
        changes["roles"] = sorted(set(changes["roles"]))
        _check_roles(p, changes["roles"], user.company_id)
    if changes.get("employee_id") is not None:
        if user.company_id is None:
            raise ApiError(422, "INVALID_EMPLOYEE", "A Super-Admin cannot be an employee")
        _employee_in_company(db, user.company_id, changes["employee_id"])
    password = changes.pop("password", None)
    before = audit.snapshot(user)
    _apply(user, changes)
    if password:
        user.password_hash = hash_secret(password)
        auth_repo.revoke_all(db, user_id=user.id)
    flush_or_conflict(db)
    audit.record(
        db,
        p,
        "app_user",
        user.id,
        "UPDATE",
        before,
        audit.snapshot(user),
        reason="password reset" if password else None,
        company_id=user.company_id,
    )
    commit_or_conflict(db)
    return user


def set_user_active(db: Session, p: Principal, user_id: int, active: bool) -> AppUser:
    user = _get_user(db, p, user_id)
    if user.id == p.id and not active:
        raise ApiError(422, "CANNOT_DEACTIVATE_SELF", "You cannot deactivate your own account")
    _set_active(db, p, user, "app_user", active, user.company_id)
    if not active:
        auth_repo.revoke_all(db, user_id=user.id)
    commit_or_conflict(db)
    return user


def _scope_names(db: Session, items: list[UserScope] | list[s.ScopeItem]) -> list[s.ScopeOut]:
    site_ids = [i.scope_id for i in items if i.scope_type == "SITE"]
    team_ids = [i.scope_id for i in items if i.scope_type == "TEAM"]
    names = {
        ("SITE", i): n
        for i, n in db.execute(select(Site.id, Site.name).where(Site.id.in_(site_ids))).tuples()
    }
    names |= {
        ("TEAM", i): n
        for i, n in db.execute(select(Team.id, Team.name).where(Team.id.in_(team_ids))).tuples()
    }
    return [
        s.ScopeOut(
            scope_type=i.scope_type,
            scope_id=i.scope_id,
            name=names.get((i.scope_type, i.scope_id), "?"),
        )
        for i in items
    ]


def list_scopes(db: Session, p: Principal, user_id: int) -> list[s.ScopeOut]:
    _get_user(db, p, user_id)
    return _scope_names(db, repo.scopes_of(db, user_id))


def replace_scopes(db: Session, p: Principal, user_id: int, body: s.ScopesIn) -> list[s.ScopeOut]:
    """FR-ORG-07: sets the sites/teams a Manager is responsible for."""
    user = _get_user(db, p, user_id)
    if user.company_id is None:
        raise ApiError(422, "INVALID_SCOPE", "Super-Admin accounts have no scope")
    items = list({(i.scope_type, i.scope_id): i for i in body.items}.values())
    for item in items:
        obj: Site | Team | None = (
            db.get(Site, item.scope_id)
            if item.scope_type == "SITE"
            else db.get(Team, item.scope_id)
        )
        if obj is None or obj.company_id != user.company_id:
            raise ApiError(
                422, "INVALID_SCOPE", f"{item.scope_type} {item.scope_id} not found in this company"
            )
    before = [i.model_dump() for i in _scope_names(db, repo.scopes_of(db, user.id))]
    db.execute(delete(UserScope).where(UserScope.user_id == user.id))
    db.add_all(
        UserScope(user_id=user.id, scope_type=i.scope_type, scope_id=i.scope_id) for i in items
    )
    after = _scope_names(db, items)
    audit.record(
        db,
        p,
        "user_scope",
        user.id,
        "REPLACE",
        {"items": before},
        {"items": [i.model_dump() for i in after]},
        company_id=user.company_id,
    )
    commit_or_conflict(db)
    return after
