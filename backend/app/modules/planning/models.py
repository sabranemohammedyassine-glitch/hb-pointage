from datetime import date, time

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    ForeignKey,
    Integer,
    Text,
    Time,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ExcludeConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin

SCHEDULE_TYPES = ("FIXED", "VARIABLE", "SHIFT", "SITE_DEFAULT", "EXCEPTION")
BREAK_MODES = ("NONE", "FIXED", "RULE")
TARGET_TYPES = ("EMPLOYEE", "TEAM", "SITE")
ABSENCE_TYPES = ("LEAVE", "SICK", "MISSION", "TRAINING", "OTHER")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class Schedule(IdMixin, TimestampMixin, Base):
    """Work schedule (FR-PLN-01). `version` is bumped whenever its days change."""

    __tablename__ = "schedule"
    __table_args__ = (
        CheckConstraint(_in("schedule_type", SCHEDULE_TYPES), name="schedule_type"),
        CheckConstraint(
            "schedule_type <> 'SHIFT' OR (rotation_slots > 0 AND rotation_slot_days > 0)",
            name="shift_rotation",
        ),
    )

    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    name: Mapped[str] = mapped_column(Text)
    schedule_type: Mapped[str] = mapped_column(Text)
    # Optional override of the company rule set (a specific version).
    rule_set_id: Mapped[int | None] = mapped_column(ForeignKey("rule_set.id", ondelete="RESTRICT"))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    # SHIFT only: the cycle has `rotation_slots` slots of `rotation_slot_days` days each.
    rotation_slots: Mapped[int | None] = mapped_column(Integer)
    rotation_slot_days: Mapped[int | None] = mapped_column(Integer)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class ScheduleDay(IdMixin, TimestampMixin, Base):
    """One weekday (ISO 1-7) of a schedule, or one rotation slot of a SHIFT (FR-PLN-02)."""

    __tablename__ = "schedule_day"
    __table_args__ = (
        UniqueConstraint("schedule_id", "weekday", name="uq_schedule_day_weekday"),
        UniqueConstraint("schedule_id", "rotation_index", name="uq_schedule_day_rotation"),
        CheckConstraint("(weekday IS NULL) <> (rotation_index IS NULL)", name="slot"),
        CheckConstraint("weekday IS NULL OR weekday BETWEEN 1 AND 7", name="weekday"),
        CheckConstraint(_in("break_mode", BREAK_MODES), name="break_mode"),
        CheckConstraint(
            "NOT working OR (start_time IS NOT NULL AND end_time IS NOT NULL)", name="times"
        ),
        CheckConstraint(
            "break_minutes >= 0 AND tol_late_min >= 0 AND tol_early_min >= 0"
            " AND ot_threshold_min >= 0",
            name="non_negative",
        ),
    )

    schedule_id: Mapped[int] = mapped_column(
        ForeignKey("schedule.id", ondelete="CASCADE"), index=True
    )
    weekday: Mapped[int | None] = mapped_column(Integer)
    rotation_index: Mapped[int | None] = mapped_column(Integer)
    working: Mapped[bool] = mapped_column(Boolean)
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    # VARIABLE: arrival window is [start_time, arrival_window_end]; target_minutes applies.
    arrival_window_end: Mapped[time | None] = mapped_column(Time)
    target_minutes: Mapped[int | None] = mapped_column(Integer)
    break_mode: Mapped[str] = mapped_column(Text, server_default="FIXED")
    break_minutes: Mapped[int] = mapped_column(Integer, server_default="0")
    # RULE: the break applies only when gross ≥ break_min_presence (BR-04).
    break_min_presence: Mapped[int | None] = mapped_column(Integer)
    tol_late_min: Mapped[int] = mapped_column(Integer, server_default="0")
    tol_early_min: Mapped[int] = mapped_column(Integer, server_default="0")
    ot_threshold_min: Mapped[int] = mapped_column(Integer, server_default="0")
    max_close_time: Mapped[time | None] = mapped_column(Time)


class ScheduleAssignment(IdMixin, TimestampMixin, Base):
    """Schedule ↔ employee, team or site over a validity period (FR-PLN-04, DR-04)."""

    __tablename__ = "schedule_assignment"
    __table_args__ = (
        CheckConstraint(_in("target_type", TARGET_TYPES), name="target_type"),
        CheckConstraint("valid_to IS NULL OR valid_to >= valid_from", name="period"),
        ExcludeConstraint(
            (text("target_type"), "="),
            (text("target_id"), "="),
            (text("daterange(valid_from, valid_to, '[]')"), "&&"),
            name="ex_schedule_assignment_overlap",
            using="gist",
        ),
    )

    schedule_id: Mapped[int] = mapped_column(
        ForeignKey("schedule.id", ondelete="RESTRICT"), index=True
    )
    target_type: Mapped[str] = mapped_column(Text)
    target_id: Mapped[int] = mapped_column(BigInteger)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_to: Mapped[date | None] = mapped_column(Date)
    # SHIFT: the date on which rotation slot 0 starts.
    rotation_anchor: Mapped[date | None] = mapped_column(Date)


class ScheduleException(IdMixin, TimestampMixin, Base):
    """One-off schedule for an employee or a team on a date (FR-PLN-01/05)."""

    __tablename__ = "schedule_exception"
    __table_args__ = (
        CheckConstraint("(employee_id IS NULL) <> (team_id IS NULL)", name="target"),
        CheckConstraint(
            "NOT working OR (start_time IS NOT NULL AND end_time IS NOT NULL)", name="times"
        ),
        ExcludeConstraint(
            (text("coalesce(employee_id, 0)"), "="),
            (text("coalesce(team_id, 0)"), "="),
            (text("day"), "="),
            name="ex_schedule_exception_day",
            using="gist",
            where=text("active"),
        ),
    )

    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    employee_id: Mapped[int | None] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    team_id: Mapped[int | None] = mapped_column(ForeignKey("team.id", ondelete="RESTRICT"))
    day: Mapped[date] = mapped_column(Date)
    working: Mapped[bool] = mapped_column(Boolean)
    start_time: Mapped[time | None] = mapped_column(Time)
    end_time: Mapped[time | None] = mapped_column(Time)
    break_minutes: Mapped[int] = mapped_column(Integer, server_default="0")
    tol_late_min: Mapped[int] = mapped_column(Integer, server_default="0")
    tol_early_min: Mapped[int] = mapped_column(Integer, server_default="0")
    reason: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Absence(IdMixin, TimestampMixin, Base):
    """Leave, sickness, mission… over a date range (FR-PLN-06)."""

    __tablename__ = "absence"
    __table_args__ = (
        CheckConstraint(_in("absence_type", ABSENCE_TYPES), name="absence_type"),
        CheckConstraint("date_to >= date_from", name="period"),
        ExcludeConstraint(
            (text("employee_id"), "="),
            (text("daterange(date_from, date_to, '[]')"), "&&"),
            name="ex_absence_overlap",
            using="gist",
            where=text("active"),
        ),
    )

    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    employee_id: Mapped[int] = mapped_column(
        ForeignKey("employee.id", ondelete="RESTRICT"), index=True
    )
    absence_type: Mapped[str] = mapped_column(Text)
    date_from: Mapped[date] = mapped_column(Date)
    date_to: Mapped[date] = mapped_column(Date)
    comment: Mapped[str | None] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))


class Holiday(IdMixin, TimestampMixin, Base):
    """Public holiday of a company (FR-PLN-06)."""

    __tablename__ = "holiday"
    __table_args__ = (UniqueConstraint("company_id", "day", name="uq_holiday_day"),)

    company_id: Mapped[int] = mapped_column(ForeignKey("company.id", ondelete="RESTRICT"))
    day: Mapped[date] = mapped_column(Date)
    label: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
