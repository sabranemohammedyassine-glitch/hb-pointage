"""Login, refresh-token rotation and logout (DE-API-01, DE-SEC-01/02)."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.context import client_ip_var
from app.core.deps import EMPLOYEE, Principal
from app.core.errors import ApiError
from app.core.ratelimit import login_limiter
from app.core.security import (
    AccessClaims,
    create_access_token,
    hash_refresh_token,
    hash_secret,
    new_refresh_token,
    verify_secret,
)
from app.modules.audit import service as audit
from app.modules.auth import repository as repo
from app.modules.auth.models import Device, RefreshToken
from app.modules.auth.schemas import MeOut
from app.modules.org.models import AppUser, Company, Employee

INVALID_CREDENTIALS = ApiError(401, "INVALID_CREDENTIALS", "Invalid login or password")


@dataclass
class IssuedTokens:
    access_token: str
    refresh_token: str
    expires_in: int
    me: MeOut


def me_of_user(user: AppUser) -> MeOut:
    return MeOut(
        kind="user",
        id=user.id,
        full_name=user.full_name,
        email=user.email,
        company_id=user.company_id,
        roles=list(user.roles),
        employee_id=user.employee_id,
    )


def me_of_employee(emp: Employee) -> MeOut:
    return MeOut(
        kind="employee",
        id=emp.id,
        full_name=f"{emp.first_name} {emp.last_name}",
        email=emp.email,
        company_id=emp.company_id,
        roles=[EMPLOYEE],
        employee_id=emp.id,
    )


def me_of_principal(p: Principal) -> MeOut:
    return MeOut(
        kind=p.kind,
        id=p.id,
        full_name=p.full_name,
        email=p.email,
        company_id=p.company_id,
        roles=sorted(p.roles),
        employee_id=p.employee_id,
    )


def _company_active(db: Session, company_id: int | None) -> bool:
    if company_id is None:
        return True  # Super-Admin
    company = db.get(Company, company_id)
    return company is not None and company.active


def _issue(
    db: Session,
    *,
    user: AppUser | None = None,
    employee: Employee | None = None,
    device: Device | None = None,
    family: str | None = None,
) -> IssuedTokens:
    settings = get_settings()
    if user is not None:
        claims = AccessClaims(
            sub=user.id, kind="user", company_id=user.company_id, roles=list(user.roles)
        )
        me = me_of_user(user)
    else:
        assert employee is not None
        claims = AccessClaims(
            sub=employee.id,
            kind="employee",
            company_id=employee.company_id,
            roles=[EMPLOYEE],
            device_id=device.id if device else None,
        )
        me = me_of_employee(employee)
    raw = new_refresh_token()
    db.add(
        RefreshToken(
            token_hash=hash_refresh_token(raw),
            family=family or uuid.uuid4().hex,
            user_id=user.id if user else None,
            employee_id=employee.id if employee else None,
            device_id=device.id if device else None,
            expires_at=datetime.now(UTC) + timedelta(seconds=settings.jwt_refresh_ttl),
        )
    )
    return IssuedTokens(create_access_token(claims), raw, settings.jwt_access_ttl, me)


def web_login(db: Session, email: str, password: str) -> IssuedTokens:
    login_limiter.check(email, client_ip_var.get())
    user = repo.user_by_email(db, email)
    if not verify_secret(password, user.password_hash if user else None) or user is None:
        raise INVALID_CREDENTIALS
    if not user.active or not _company_active(db, user.company_id):
        raise ApiError(403, "ACCOUNT_INACTIVE", "Account inactive")
    login_limiter.reset(email, client_ip_var.get())
    tokens = _issue(db, user=user)
    db.commit()
    return tokens


def mobile_login(
    db: Session, login: str, pin: str, device_uid: str, device_model: str | None
) -> IssuedTokens:
    login_limiter.check(login, client_ip_var.get())
    emp = repo.employee_by_login(db, login)
    if not verify_secret(pin, emp.pin_hash if emp else None) or emp is None:
        raise INVALID_CREDENTIALS
    if not emp.active or not _company_active(db, emp.company_id):  # FR-AUT-06
        raise ApiError(403, "INACTIVE_EMPLOYEE", "Employee inactive")
    login_limiter.reset(login, client_ip_var.get())

    # Sprint 1 logs the device only; binding/approval (FR-AUT-05) is a later increment.
    device = repo.device_for(db, emp.id, device_uid)
    now = datetime.now(UTC)
    if device is None:
        device = Device(
            employee_id=emp.id,
            device_uid=device_uid,
            model=device_model,
            status="ACTIVE",
            last_seen_at=now,
        )
        db.add(device)
        db.flush()
    else:
        if device.status == "REVOKED":
            raise ApiError(403, "DEVICE_NOT_ALLOWED", "This device is not allowed")
        device.last_seen_at = now
        device.model = device_model or device.model
    tokens = _issue(db, employee=emp, device=device)
    db.commit()
    return tokens


def refresh(db: Session, raw_token: str) -> IssuedTokens:
    token = repo.refresh_by_hash(db, hash_refresh_token(raw_token))
    invalid = ApiError(401, "INVALID_REFRESH_TOKEN", "Invalid refresh token")
    if token is None:
        raise invalid
    if token.revoked_at is not None:
        # A rotated token was replayed: assume theft and end the whole session family.
        repo.revoke_family(db, token.family)
        db.commit()
        raise invalid
    if token.expires_at <= datetime.now(UTC):
        raise invalid

    token.revoked_at = datetime.now(UTC)
    if token.user_id is not None:
        user = db.get(AppUser, token.user_id)
        if user is None or not user.active or not _company_active(db, user.company_id):
            db.commit()
            raise ApiError(403, "ACCOUNT_INACTIVE", "Account inactive")
        tokens = _issue(db, user=user, family=token.family)
    else:
        assert token.employee_id is not None
        emp = db.get(Employee, token.employee_id)
        if emp is None or not emp.active or not _company_active(db, emp.company_id):
            db.commit()
            raise ApiError(403, "INACTIVE_EMPLOYEE", "Employee inactive")
        device = db.get(Device, token.device_id) if token.device_id else None
        tokens = _issue(db, employee=emp, device=device, family=token.family)
    db.commit()
    return tokens


def logout(db: Session, raw_token: str | None) -> None:
    if not raw_token:
        return
    token = repo.refresh_by_hash(db, hash_refresh_token(raw_token))
    if token is not None:
        repo.revoke_family(db, token.family)
        db.commit()


def change_password(db: Session, principal: Principal, current: str, new: str) -> None:
    user = db.get(AppUser, principal.id)
    if user is None or not verify_secret(current, user.password_hash):
        raise ApiError(400, "INVALID_CURRENT_PASSWORD", "Current password is incorrect")
    user.password_hash = hash_secret(new)
    repo.revoke_all(db, user_id=user.id)
    audit.record(db, principal, "app_user", user.id, "CHANGE_PASSWORD")
    db.commit()
