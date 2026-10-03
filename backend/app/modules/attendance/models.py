from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin

# SDD §8.1, plus OFF for a rest day or holiday without punches.
DAY_STATUSES = (
    "SCHEDULED",
    "PRESENT",
    "ABSENT",
    "EXCUSED",
    "OFF",
    "CLOSED",
    "TO_REVIEW",
    "VALID",
    "PENDING_VALIDATION",
    "LOCKED",
)
DAY_KINDS = ("WORKDAY", "REST", "HOLIDAY")
# SDD §8.3. APPROVED and REJECTED are the final (HR) decisions.
VALIDATION_STATUSES = (
    "NOT_REQUIRED",
    "PENDING",
    "MANAGER_APPROVED",
    "MANAGER_REJECTED",
    "APPROVED",
    "REJECTED",
)
FINAL_VALIDATIONS = ("APPROVED", "REJECTED")
SEVERITIES = ("BLOCKING", "WARNING")
ANOMALY_STATUSES = ("OPEN", "RESOLVED", "DISMISSED", "AUTO_CLEARED")
# FR-ANO-03. Punch-level actions go through the effective punches (SDD §5.5).
CORRECTION_ACTIONS = (
    "ADD_PUNCH",
    "ADJUST_TIME",
    "NEUTRALIZE",
    "CHANGE_SITE",
    "MARK_ABSENCE",
    "DISMISS_ANOMALY",
)
# PENDING_HR: made by a Manager, waiting for HR (FR-VAL-06); not applied until confirmed.
CORRECTION_STATUSES = ("ACTIVE", "PENDING_HR", "REJECTED")
OT_DECISIONS = ("APPROVE", "ADJUST", "REJECT")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class AttendanceDay(IdMixin, TimestampMixin, Base):
    """Calculated attendance day (FR-CAL-01/02). Upserted by the attendance service."""

    __tablename__ = "attendance_day"
    __table_args__ = (
        UniqueConstraint("employee_id", "work_date", name="uq_attendance_day_employee_date"),
        CheckConstraint(_in("status", DAY_STATUSES), name="status"),
        CheckConstraint(_in("day_kind", DAY_KINDS), name="day_kind"),
        CheckConstraint(
            f"validation_status IS NULL OR {_in('validation_status', VALIDATION_STATUSES)}",
            name="validation_status",
        ),
        Index("ix_attendance_day_site_date", "site_id", "work_date"),
        Index("ix_attendance_day_status", "status"),
    )

    employee_id: Mapped[int] = mapped_column(ForeignKey("employee.id", ondelete="RESTRICT"))
    work_date: Mapped[date] = mapped_column(Date)
    site_id: Mapped[int | None] = mapped_column(ForeignKey("site.id", ondelete="RESTRICT"))
    schedule_id: Mapped[int | None] = mapped_column(ForeignKey("schedule.id", ondelete="RESTRICT"))
    schedule_version: Mapped[int | None] = mapped_column(Integer)
    rule_set_id: Mapped[int | None] = mapped_column(ForeignKey("rule_set.id", ondelete="RESTRICT"))
    rule_set_version: Mapped[int | None] = mapped_column(Integer)
    day_kind: Mapped[str] = mapped_column(Text)
    expected_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    expected_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actual_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    actual_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    late_min: Mapped[int] = mapped_column(Integer, server_default="0")
    late_retained_min: Mapped[int] = mapped_column(Integer, server_default="0")
    early_min: Mapped[int] = mapped_column(Integer, server_default="0")
    early_retained_min: Mapped[int] = mapped_column(Integer, server_default="0")
    gross_min: Mapped[int] = mapped_column(Integer, server_default="0")
    break_min: Mapped[int] = mapped_column(Integer, server_default="0")
    net_min: Mapped[int] = mapped_column(Integer, server_default="0")
    target_min: Mapped[int] = mapped_column(Integer, server_default="0")
    normal_min: Mapped[int] = mapped_column(Integer, server_default="0")
    surplus_net_min: Mapped[int] = mapped_column(Integer, server_default="0")
    after_end_min: Mapped[int] = mapped_column(Integer, server_default="0")
    ot_candidate_min: Mapped[int] = mapped_column(Integer, server_default="0")
    untracked_surplus_min: Mapped[int] = mapped_column(Integer, server_default="0")
    ot_retained_min: Mapped[int | None] = mapped_column(Integer)
    ot_by_category: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    # Retained overtime per category (FR-VAL-05): the candidate categories, scaled to the
    # retained minutes; empty while the overtime is not retained.
    ot_retained_by_category: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    status: Mapped[str] = mapped_column(Text)
    validation_status: Mapped[str | None] = mapped_column(Text)
    locked: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    input_hash: Mapped[str] = mapped_column(Text)


class Anomaly(IdMixin, TimestampMixin, Base):
    """Anomaly raised by the engine on a day (FR-ANO-01), with its lifecycle (SDD §8.2)."""

    __tablename__ = "anomaly"
    __table_args__ = (
        CheckConstraint(_in("severity", SEVERITIES), name="severity"),
        CheckConstraint(_in("status", ANOMALY_STATUSES), name="status"),
        Index("ix_anomaly_status_code", "status", "code"),
    )

    attendance_day_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_day.id", ondelete="RESTRICT"), index=True
    )
    punch_id: Mapped[int | None] = mapped_column(ForeignKey("punch.id", ondelete="RESTRICT"))
    code: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="OPEN")
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    comment: Mapped[str | None] = mapped_column(Text)


class RecalcQueue(IdMixin, Base):
    """Days waiting to be recalculated (DE-JOB-02). One row per (employee, date)."""

    __tablename__ = "recalc_queue"
    __table_args__ = (
        UniqueConstraint("employee_id", "work_date", name="uq_recalc_queue_employee_date"),
    )

    employee_id: Mapped[int] = mapped_column(ForeignKey("employee.id", ondelete="CASCADE"))
    work_date: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    enqueued_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PeriodLock(IdMixin, Base):
    """Locked payroll month (FR-CAL-11): its days are never recalculated until unlocked."""

    __tablename__ = "period_lock"
    __table_args__ = (
        UniqueConstraint("company_id", "month", name="uq_period_lock_month"),
        CheckConstraint("extract(day from month) = 1", name="month_start"),
    )

    company_id: Mapped[int] = mapped_column(ForeignKey("company.id", ondelete="RESTRICT"))
    month: Mapped[date] = mapped_column(Date)
    locked_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    locked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Correction(IdMixin, Base):
    """HR correction of a day (FR-ANO-03/04). The raw punch is never modified: the engine
    applies active, non-reverted corrections over the raw punches (SDD §5.5)."""

    __tablename__ = "correction"
    __table_args__ = (
        CheckConstraint(_in("action", CORRECTION_ACTIONS), name="action"),
        CheckConstraint(_in("status", CORRECTION_STATUSES), name="status"),
        CheckConstraint("length(trim(reason)) > 0", name="reason_required"),
    )

    attendance_day_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_day.id", ondelete="RESTRICT"), index=True
    )
    # The punch adjusted or neutralised, or the one an ADD_PUNCH created.
    punch_id: Mapped[int | None] = mapped_column(
        ForeignKey("punch.id", ondelete="RESTRICT"), index=True
    )
    anomaly_id: Mapped[int | None] = mapped_column(ForeignKey("anomaly.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(Text)
    old_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    new_value: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="ACTIVE")
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    reviewed_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reverted: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    reverted_by: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    reverted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def applied(self) -> bool:
        return self.status == "ACTIVE" and not self.reverted


class OtValidation(IdMixin, Base):
    """One decision of the overtime validation workflow (FR-VAL-01…03, SDD §8.3)."""

    __tablename__ = "ot_validation"
    __table_args__ = (
        CheckConstraint("level IN (1, 2)", name="level"),
        CheckConstraint(_in("decision", OT_DECISIONS), name="decision"),
        CheckConstraint("minutes >= 0", name="minutes"),
    )

    attendance_day_id: Mapped[int] = mapped_column(
        ForeignKey("attendance_day.id", ondelete="RESTRICT"), index=True
    )
    level: Mapped[int] = mapped_column(Integer)
    decision: Mapped[str] = mapped_column(Text)
    minutes: Mapped[int] = mapped_column(Integer)
    # The candidate the decision was taken on: a later change restarts the workflow.
    candidate_min: Mapped[int] = mapped_column(Integer)
    comment: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("app_user.id", ondelete="RESTRICT"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
