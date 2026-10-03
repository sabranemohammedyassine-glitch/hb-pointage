from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin

DEVICE_STATUSES = ("ACTIVE", "PENDING", "REVOKED")


class RefreshToken(IdMixin, Base):
    """Opaque refresh token, stored hashed and rotated on each use (DE-SEC-01).

    Tokens from one login share a `family`; reusing a rotated token revokes the family.
    """

    __tablename__ = "refresh_token"
    __table_args__ = (
        CheckConstraint("(user_id IS NOT NULL) <> (employee_id IS NOT NULL)", name="one_principal"),
    )

    token_hash: Mapped[str] = mapped_column(Text, unique=True)
    family: Mapped[str] = mapped_column(Text, index=True)
    user_id: Mapped[int | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"), index=True
    )
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employee.id", ondelete="CASCADE"), index=True
    )
    device_id: Mapped[int | None] = mapped_column(ForeignKey("device.id", ondelete="SET NULL"))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Device(IdMixin, TimestampMixin, Base):
    """Phone used by an employee. Sprint 1 only logs it; binding (FR-AUT-05) comes later."""

    __tablename__ = "device"
    __table_args__ = (
        CheckConstraint(
            f"status IN ({', '.join(repr(s) for s in DEVICE_STATUSES)})", name="status"
        ),
        UniqueConstraint("employee_id", "device_uid", name="uq_device_employee_uid"),
    )

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    device_uid: Mapped[str] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="ACTIVE")
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
