import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin

PUNCH_TYPES = ("IN", "OUT")
PUNCH_SOURCES = ("MANUAL", "AUTO_GEOFENCE", "AUTO_SAFETY_CLOSE", "HR_CORRECTION")
PUNCH_STATUSES = ("ACCEPTED", "ACCEPTED_WITH_ANOMALY")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Punch(IdMixin, Base):
    """Raw, immutable punch (DR-01). The app DB role has no UPDATE/DELETE on this table."""

    __tablename__ = "punch"
    __table_args__ = (
        CheckConstraint(_in("punch_type", PUNCH_TYPES), name="punch_type"),
        CheckConstraint(_in("source", PUNCH_SOURCES), name="source"),
        CheckConstraint(_in("status", PUNCH_STATUSES), name="status"),
        Index("ix_punch_employee_event_time", "employee_id", "event_time"),
    )

    client_uuid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True)
    employee_id: Mapped[int] = mapped_column(ForeignKey("employee.id", ondelete="RESTRICT"))
    site_id: Mapped[int | None] = mapped_column(
        ForeignKey("site.id", ondelete="RESTRICT"), index=True
    )
    device_id: Mapped[int | None] = mapped_column(ForeignKey("device.id", ondelete="RESTRICT"))
    punch_type: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    server_received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    device_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Authoritative instant used by the engine (DE-DB-03).
    event_time: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    mono_ms: Mapped[int | None] = mapped_column(BigInteger)
    boot_count: Mapped[int | None] = mapped_column(Integer)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    accuracy_m: Mapped[float | None] = mapped_column(Float)
    distance_m: Mapped[float | None] = mapped_column(Float)
    status: Mapped[str] = mapped_column(Text)
    anomaly_code: Mapped[str | None] = mapped_column(Text)
    offline: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    mock_location: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    auto_exit_meta: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RejectedPunchAttempt(IdMixin, Base):
    """Refused punch, kept for audit without creating an attendance event (FR-PNT-10)."""

    __tablename__ = "rejected_punch_attempt"
    __table_args__ = (Index("ix_rejected_punch_attempt_attempted_at", "attempted_at"),)

    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    client_uuid: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    punch_type: Mapped[str] = mapped_column(Text)
    site_id: Mapped[int | None] = mapped_column(ForeignKey("site.id", ondelete="RESTRICT"))
    device_id: Mapped[int | None] = mapped_column(ForeignKey("device.id", ondelete="RESTRICT"))
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    device_time: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    accuracy_m: Mapped[float | None] = mapped_column(Float)
    distance_m: Mapped[float | None] = mapped_column(Float)
    mock_location: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    reason: Mapped[str] = mapped_column(Text)
