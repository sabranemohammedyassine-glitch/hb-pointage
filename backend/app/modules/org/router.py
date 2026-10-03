"""Organisation endpoints. Roles follow the RBAC matrix (SRS §10.1). No DELETE (FR-ORG-08)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import ADMINS, COMPANY_ADMIN, HR, STAFF, SUPER_ADMIN, Principal, require_roles
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.scope import get_visible
from app.core.timeutil import today_local
from app.modules.org import repository as repo
from app.modules.org import schemas as s
from app.modules.org import service
from app.modules.org.models import Company, Employee, Site, Team

router = APIRouter(tags=["org"])

read_org = require_roles(*STAFF)
admin = require_roles(*ADMINS)
admin_or_hr = require_roles(SUPER_ADMIN, COMPANY_ADMIN, HR)
super_admin = require_roles(SUPER_ADMIN)


# --- Companies --------------------------------------------------------------


@router.get("/companies", response_model=Page[s.CompanyOut], tags=["companies"])
def list_companies(
    active: bool | None = None,
    q: str | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read_org),
    db: Session = Depends(get_db),
) -> Page[s.CompanyOut]:
    rows, total = paginate(db, repo.companies(p, active=active, q=q), pg)
    return Page(
        items=[s.CompanyOut.model_validate(r) for r in rows], total=total, **pg.model_dump()
    )


@router.post(
    "/companies",
    response_model=s.CompanyOut,
    status_code=status.HTTP_201_CREATED,
    tags=["companies"],
)
def create_company(
    body: s.CompanyCreate, p: Principal = Depends(super_admin), db: Session = Depends(get_db)
) -> Company:
    return service.create_company(db, p, body)


@router.get("/companies/{company_id}", response_model=s.CompanyOut, tags=["companies"])
def get_company(
    company_id: int, p: Principal = Depends(read_org), db: Session = Depends(get_db)
) -> Company:
    return get_visible(db, p, Company, company_id)


@router.patch("/companies/{company_id}", response_model=s.CompanyOut, tags=["companies"])
def update_company(
    company_id: int,
    body: s.CompanyUpdate,
    p: Principal = Depends(super_admin),
    db: Session = Depends(get_db),
) -> Company:
    return service.update_company(db, p, company_id, body)


@router.patch("/companies/{company_id}/deactivate", response_model=s.CompanyOut, tags=["companies"])
def deactivate_company(
    company_id: int, p: Principal = Depends(super_admin), db: Session = Depends(get_db)
) -> Company:
    return service.set_company_active(db, p, company_id, False)


@router.patch("/companies/{company_id}/activate", response_model=s.CompanyOut, tags=["companies"])
def activate_company(
    company_id: int, p: Principal = Depends(super_admin), db: Session = Depends(get_db)
) -> Company:
    return service.set_company_active(db, p, company_id, True)


# --- Sites ------------------------------------------------------------------


@router.get("/sites", response_model=Page[s.SiteOut], tags=["sites"])
def list_sites(
    company_id: int | None = None,
    active: bool | None = None,
    q: str | None = None,
    city: str | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read_org),
    db: Session = Depends(get_db),
) -> Page[s.SiteOut]:
    stmt = repo.sites(p, company_id=company_id, active=active, q=q, city=city)
    rows, total = paginate(db, stmt, pg)
    return Page(items=[s.SiteOut.model_validate(r) for r in rows], total=total, **pg.model_dump())


@router.post(
    "/sites", response_model=s.SiteOut, status_code=status.HTTP_201_CREATED, tags=["sites"]
)
def create_site(
    body: s.SiteCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Site:
    return service.create_site(db, p, body)


@router.get("/sites/{site_id}", response_model=s.SiteOut, tags=["sites"])
def get_site(site_id: int, p: Principal = Depends(read_org), db: Session = Depends(get_db)) -> Site:
    return get_visible(db, p, Site, site_id)


@router.patch("/sites/{site_id}", response_model=s.SiteOut, tags=["sites"])
def update_site(
    site_id: int, body: s.SiteUpdate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Site:
    return service.update_site(db, p, site_id, body)


@router.patch("/sites/{site_id}/deactivate", response_model=s.SiteOut, tags=["sites"])
def deactivate_site(
    site_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Site:
    return service.set_site_active(db, p, site_id, False)


@router.patch("/sites/{site_id}/activate", response_model=s.SiteOut, tags=["sites"])
def activate_site(
    site_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Site:
    return service.set_site_active(db, p, site_id, True)


# --- Employees --------------------------------------------------------------


@router.get("/employees", response_model=Page[s.EmployeeOut], tags=["employees"])
def list_employees(
    company_id: int | None = None,
    site_id: int | None = None,
    team_id: int | None = None,
    department: str | None = None,
    active: bool | None = None,
    q: str | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read_org),
    db: Session = Depends(get_db),
) -> Page[s.EmployeeOut]:
    stmt = repo.employees(
        p,
        company_id=company_id,
        site_id=site_id,
        team_id=team_id,
        department=department,
        active=active,
        q=q,
        day=today_local(),
    )
    rows, total = paginate(db, stmt, pg)
    return Page(items=service.employee_out(db, rows), total=total, **pg.model_dump())


@router.post(
    "/employees",
    response_model=s.EmployeeCreated,
    status_code=status.HTTP_201_CREATED,
    tags=["employees"],
)
def create_employee(
    body: s.EmployeeCreate, p: Principal = Depends(admin_or_hr), db: Session = Depends(get_db)
) -> s.EmployeeCreated:
    return service.create_employee(db, p, body)


@router.get("/employees/{employee_id}", response_model=s.EmployeeOut, tags=["employees"])
def get_employee(
    employee_id: int, p: Principal = Depends(read_org), db: Session = Depends(get_db)
) -> s.EmployeeOut:
    return service.employee_out(db, [get_visible(db, p, Employee, employee_id)])[0]


@router.patch("/employees/{employee_id}", response_model=s.EmployeeOut, tags=["employees"])
def update_employee(
    employee_id: int,
    body: s.EmployeeUpdate,
    p: Principal = Depends(admin_or_hr),
    db: Session = Depends(get_db),
) -> s.EmployeeOut:
    return service.employee_out(db, [service.update_employee(db, p, employee_id, body)])[0]


@router.patch(
    "/employees/{employee_id}/deactivate", response_model=s.EmployeeOut, tags=["employees"]
)
def deactivate_employee(
    employee_id: int, p: Principal = Depends(admin_or_hr), db: Session = Depends(get_db)
) -> s.EmployeeOut:
    return service.employee_out(db, [service.set_employee_active(db, p, employee_id, False)])[0]


@router.patch("/employees/{employee_id}/activate", response_model=s.EmployeeOut, tags=["employees"])
def activate_employee(
    employee_id: int, p: Principal = Depends(admin_or_hr), db: Session = Depends(get_db)
) -> s.EmployeeOut:
    return service.employee_out(db, [service.set_employee_active(db, p, employee_id, True)])[0]


@router.post(
    "/employees/{employee_id}/reset-credentials",
    response_model=s.CredentialsOut,
    tags=["employees"],
)
def reset_credentials(
    employee_id: int,
    body: s.CredentialsResetIn,
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> s.CredentialsOut:
    """FR-AUT-07. The PIN is returned once; it is stored hashed."""
    return service.reset_credentials(db, p, employee_id, body)


@router.get(
    "/employees/{employee_id}/assignments", response_model=list[s.AssignmentOut], tags=["employees"]
)
def list_assignments(
    employee_id: int, p: Principal = Depends(read_org), db: Session = Depends(get_db)
) -> list[s.AssignmentOut]:
    return service.list_assignments(db, p, employee_id)


@router.post(
    "/employees/{employee_id}/assignments",
    response_model=s.AssignmentOut,
    status_code=status.HTTP_201_CREATED,
    tags=["employees"],
)
def create_assignment(
    employee_id: int,
    body: s.AssignmentCreate,
    p: Principal = Depends(admin_or_hr),
    db: Session = Depends(get_db),
) -> s.AssignmentOut:
    return service.create_assignment(db, p, employee_id, body)


@router.patch(
    "/employees/{employee_id}/assignments/{assignment_id}",
    response_model=s.AssignmentOut,
    tags=["employees"],
)
def update_assignment(
    employee_id: int,
    assignment_id: int,
    body: s.AssignmentUpdate,
    p: Principal = Depends(admin_or_hr),
    db: Session = Depends(get_db),
) -> s.AssignmentOut:
    return service.update_assignment(db, p, employee_id, assignment_id, body)


# --- Teams ------------------------------------------------------------------


@router.get("/teams", response_model=Page[s.TeamOut], tags=["teams"])
def list_teams(
    company_id: int | None = None,
    site_id: int | None = None,
    active: bool | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read_org),
    db: Session = Depends(get_db),
) -> Page[s.TeamOut]:
    rows, total = paginate(
        db, repo.teams(p, company_id=company_id, site_id=site_id, active=active), pg
    )
    return Page(items=[s.TeamOut.model_validate(r) for r in rows], total=total, **pg.model_dump())


@router.post(
    "/teams", response_model=s.TeamOut, status_code=status.HTTP_201_CREATED, tags=["teams"]
)
def create_team(
    body: s.TeamCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Team:
    return service.create_team(db, p, body)


@router.get("/teams/{team_id}", response_model=s.TeamOut, tags=["teams"])
def get_team(team_id: int, p: Principal = Depends(read_org), db: Session = Depends(get_db)) -> Team:
    return get_visible(db, p, Team, team_id)


@router.patch("/teams/{team_id}", response_model=s.TeamOut, tags=["teams"])
def update_team(
    team_id: int, body: s.TeamUpdate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Team:
    return service.update_team(db, p, team_id, body)


@router.patch("/teams/{team_id}/deactivate", response_model=s.TeamOut, tags=["teams"])
def deactivate_team(
    team_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Team:
    return service.set_team_active(db, p, team_id, False)


@router.patch("/teams/{team_id}/activate", response_model=s.TeamOut, tags=["teams"])
def activate_team(
    team_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> Team:
    return service.set_team_active(db, p, team_id, True)


@router.get("/teams/{team_id}/members", response_model=list[s.MemberOut], tags=["teams"])
def list_members(
    team_id: int, p: Principal = Depends(read_org), db: Session = Depends(get_db)
) -> list[s.MemberOut]:
    return service.list_members(db, p, team_id)


@router.post(
    "/teams/{team_id}/members",
    response_model=s.MemberOut,
    status_code=status.HTTP_201_CREATED,
    tags=["teams"],
)
def add_member(
    team_id: int, body: s.MemberCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.MemberOut:
    return service.add_member(db, p, team_id, body)


@router.patch("/teams/{team_id}/members/{member_id}", response_model=s.MemberOut, tags=["teams"])
def update_member(
    team_id: int,
    member_id: int,
    body: s.MemberUpdate,
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> s.MemberOut:
    return service.update_member(db, p, team_id, member_id, body)


# --- Users ------------------------------------------------------------------


@router.get("/users", response_model=Page[s.UserOut], tags=["users"])
def list_users(
    company_id: int | None = None,
    active: bool | None = None,
    q: str | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> Page[s.UserOut]:
    rows, total = paginate(db, repo.users(p, company_id=company_id, active=active, q=q), pg)
    return Page(items=[s.UserOut.model_validate(r) for r in rows], total=total, **pg.model_dump())


@router.post(
    "/users", response_model=s.UserOut, status_code=status.HTTP_201_CREATED, tags=["users"]
)
def create_user(
    body: s.UserCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.UserOut:
    return s.UserOut.model_validate(service.create_user(db, p, body))


@router.get("/users/{user_id}", response_model=s.UserOut, tags=["users"])
def get_user(
    user_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.UserOut:
    return s.UserOut.model_validate(service.get_user(db, p, user_id))


@router.patch("/users/{user_id}", response_model=s.UserOut, tags=["users"])
def update_user(
    user_id: int, body: s.UserUpdate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.UserOut:
    return s.UserOut.model_validate(service.update_user(db, p, user_id, body))


@router.patch("/users/{user_id}/deactivate", response_model=s.UserOut, tags=["users"])
def deactivate_user(
    user_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.UserOut:
    return s.UserOut.model_validate(service.set_user_active(db, p, user_id, False))


@router.patch("/users/{user_id}/activate", response_model=s.UserOut, tags=["users"])
def activate_user(
    user_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.UserOut:
    return s.UserOut.model_validate(service.set_user_active(db, p, user_id, True))


@router.get("/users/{user_id}/scopes", response_model=list[s.ScopeOut], tags=["users"])
def list_scopes(
    user_id: int, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> list[s.ScopeOut]:
    return service.list_scopes(db, p, user_id)


@router.put("/users/{user_id}/scopes", response_model=list[s.ScopeOut], tags=["users"])
def replace_scopes(
    user_id: int, body: s.ScopesIn, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> list[s.ScopeOut]:
    """Manager scope (FR-ORG-07): replaces the list of sites and teams."""
    return service.replace_scopes(db, p, user_id, body)
