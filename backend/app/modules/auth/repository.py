from datetime import UTC, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.auth.models import Device, RefreshToken
from app.modules.org.models import AppUser, Employee


def user_by_email(db: Session, email: str) -> AppUser | None:
    return db.scalar(select(AppUser).where(func.lower(AppUser.email) == email.lower()))


def employee_by_login(db: Session, login: str) -> Employee | None:
    return db.scalar(select(Employee).where(func.lower(Employee.mobile_login) == login.lower()))


def refresh_by_hash(db: Session, token_hash: str) -> RefreshToken | None:
    return db.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash).with_for_update()
    )


def revoke_family(db: Session, family: str) -> None:
    db.execute(
        update(RefreshToken)
        .where(RefreshToken.family == family, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )


def revoke_all(db: Session, *, user_id: int | None = None, employee_id: int | None = None) -> None:
    stmt = update(RefreshToken).where(RefreshToken.revoked_at.is_(None))
    if user_id is not None:
        stmt = stmt.where(RefreshToken.user_id == user_id)
    elif employee_id is not None:
        stmt = stmt.where(RefreshToken.employee_id == employee_id)
    else:
        raise ValueError("user_id or employee_id required")
    db.execute(stmt.values(revoked_at=datetime.now(UTC)))


def device_for(db: Session, employee_id: int, device_uid: str) -> Device | None:
    return db.scalar(
        select(Device).where(Device.employee_id == employee_id, Device.device_uid == device_uid)
    )
