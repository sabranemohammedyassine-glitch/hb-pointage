"""Authentication and role dependencies (DE-SEC-01, DE-SEC-03)."""

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

import jwt
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.errors import ApiError
from app.core.security import decode_access_token
from app.modules.org.models import AppUser, Employee, Team, UserScope

SUPER_ADMIN = "SUPER_ADMIN"
COMPANY_ADMIN = "COMPANY_ADMIN"
HR = "HR"
MANAGER = "MANAGER"
EMPLOYEE = "EMPLOYEE"

ADMINS = (SUPER_ADMIN, COMPANY_ADMIN)
STAFF = (SUPER_ADMIN, COMPANY_ADMIN, HR, MANAGER)

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class Principal:
    kind: Literal["user", "employee"]
    id: int
    company_id: int | None
    roles: frozenset[str]
    full_name: str
    email: str | None = None
    employee_id: int | None = None
    device_id: int | None = None
    # Manager scope: sites directly assigned, plus the sites of assigned teams.
    site_ids: frozenset[int] = field(default_factory=frozenset)
    team_ids: frozenset[int] = field(default_factory=frozenset)

    def has(self, *roles: str) -> bool:
        return bool(self.roles.intersection(roles))

    @property
    def is_super_admin(self) -> bool:
        return SUPER_ADMIN in self.roles

    @property
    def manager_scoped(self) -> bool:
        """True when the data this principal sees is limited to its manager scope."""
        return MANAGER in self.roles and not self.has(SUPER_ADMIN, COMPANY_ADMIN, HR)


def _unauthorized(detail: str = "Authentication required") -> ApiError:
    return ApiError(401, "UNAUTHORIZED", "Unauthorized", detail)


def _load_user(db: Session, user_id: int) -> Principal:
    user = db.get(AppUser, user_id)
    if user is None or not user.active:
        raise _unauthorized("Account inactive or unknown")
    site_ids: set[int] = set()
    team_ids: set[int] = set()
    if MANAGER in user.roles:
        for scope in db.scalars(select(UserScope).where(UserScope.user_id == user.id)):
            (site_ids if scope.scope_type == "SITE" else team_ids).add(scope.scope_id)
        if team_ids:
            site_ids.update(
                sid
                for sid in db.scalars(select(Team.site_id).where(Team.id.in_(team_ids)))
                if sid is not None
            )
    return Principal(
        kind="user",
        id=user.id,
        company_id=user.company_id,
        roles=frozenset(user.roles),
        full_name=user.full_name,
        email=user.email,
        employee_id=user.employee_id,
        site_ids=frozenset(site_ids),
        team_ids=frozenset(team_ids),
    )


def _load_employee(db: Session, employee_id: int, device_id: int | None) -> Principal:
    emp = db.get(Employee, employee_id)
    if emp is None or not emp.active:  # FR-AUT-06: checked on every request
        raise ApiError(403, "INACTIVE_EMPLOYEE", "Employee inactive")
    return Principal(
        kind="employee",
        id=emp.id,
        company_id=emp.company_id,
        roles=frozenset({EMPLOYEE}),
        full_name=f"{emp.first_name} {emp.last_name}",
        email=emp.email,
        employee_id=emp.id,
        device_id=device_id,
    )


def current_principal(
    creds: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> Principal:
    if creds is None or creds.scheme.lower() != "bearer":
        raise _unauthorized()
    try:
        claims = decode_access_token(creds.credentials)
    except jwt.ExpiredSignatureError as exc:
        raise ApiError(401, "TOKEN_EXPIRED", "Access token expired") from exc
    except jwt.PyJWTError as exc:
        raise _unauthorized("Invalid token") from exc
    if claims.kind == "user":
        return _load_user(db, claims.sub)
    return _load_employee(db, claims.sub, claims.device_id)


def require_roles(*roles: str) -> Callable[[Principal], Principal]:
    """Dependency factory: the principal must be a web user holding one of `roles`."""

    def dep(principal: Principal = Depends(current_principal)) -> Principal:
        if principal.kind != "user" or not principal.has(*roles):
            raise ApiError(403, "FORBIDDEN", "Forbidden", "Insufficient role")
        return principal

    return dep


def require_employee(principal: Principal = Depends(current_principal)) -> Principal:
    if principal.kind != "employee":
        raise ApiError(403, "FORBIDDEN", "Forbidden", "Mobile employee session required")
    return principal
