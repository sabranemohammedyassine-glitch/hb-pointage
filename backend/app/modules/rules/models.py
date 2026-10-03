from datetime import datetime, time
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    Text,
    Time,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, IdMixin, TimestampMixin

OVERTIME_MODES = ("NET_SURPLUS", "AFTER_SCHEDULED_END")
LATE_MODES = ("FULL", "MINUS_TOLERANCE")
OT_VALIDATIONS = ("AUTOMATIC", "REQUIRES_VALIDATION")
GPS_POLICIES = ("ACCEPT_WITH_ANOMALY", "REFUSE")
OUT_OF_ZONE_POLICIES = ("BLOCK", "ACCEPT_WITH_ANOMALY")
SAFETY_CLOSE_POLICIES = ("PLANNED_END", "LAST_KNOWN_INSIDE", "NONE")
BELOW_THRESHOLD_POLICIES = ("DROP", "UNTRACKED")
NO_SCHEDULE_POLICIES = ("SURPLUS_PENDING", "NORMAL")
HOLIDAY_WORK_MODES = ("OVERTIME", "WORKED_HOLIDAY")
DAY_KINDS = ("WORKDAY", "REST", "HOLIDAY")
BANDS = ("DAY", "NIGHT")


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(v) for v in values)})"


class RuleSet(IdMixin, TimestampMixin, Base):
    """Versioned calculation rules of a company (FR-CAL-03…06). Rows are never updated
    in place: every change inserts the next version (SDD §5.4)."""

    __tablename__ = "rule_set"
    __table_args__ = (
        UniqueConstraint("company_id", "version", name="uq_rule_set_version"),
        CheckConstraint(_in("overtime_mode", OVERTIME_MODES), name="overtime_mode"),
        CheckConstraint(_in("late_mode", LATE_MODES), name="late_mode"),
        CheckConstraint(_in("ot_validation", OT_VALIDATIONS), name="ot_validation"),
        CheckConstraint(_in("gps_policy", GPS_POLICIES), name="gps_policy"),
        CheckConstraint(_in("out_of_zone_policy", OUT_OF_ZONE_POLICIES), name="out_of_zone_policy"),
        CheckConstraint(
            _in("safety_close_policy", SAFETY_CLOSE_POLICIES), name="safety_close_policy"
        ),
        CheckConstraint(
            _in("below_threshold_policy", BELOW_THRESHOLD_POLICIES), name="below_threshold_policy"
        ),
        CheckConstraint(_in("no_schedule_policy", NO_SCHEDULE_POLICIES), name="no_schedule_policy"),
        CheckConstraint(_in("holiday_work_mode", HOLIDAY_WORK_MODES), name="holiday_work_mode"),
        CheckConstraint("rest_weekday BETWEEN 1 AND 7", name="rest_weekday"),
        CheckConstraint("validation_levels BETWEEN 1 AND 2", name="validation_levels"),
    )

    company_id: Mapped[int] = mapped_column(
        ForeignKey("company.id", ondelete="RESTRICT"), index=True
    )
    version: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(Text)
    overtime_mode: Mapped[str] = mapped_column(Text, server_default="NET_SURPLUS")
    late_mode: Mapped[str] = mapped_column(Text, server_default="FULL")
    ot_validation: Mapped[str] = mapped_column(Text, server_default="REQUIRES_VALIDATION")
    validation_levels: Mapped[int] = mapped_column(Integer, server_default="1")
    # BR-15 legal bases, in minutes (44 h / 191 h).
    weekly_base_min: Mapped[int] = mapped_column(Integer, server_default="2640")
    monthly_base_min: Mapped[int] = mapped_column(Integer, server_default="11460")
    # BR-07 optional daily ceiling on normal time.
    daily_max_normal_min: Mapped[int | None] = mapped_column(Integer)
    # BR-13 night band and weekly rest day (ISO weekday, 7 = Sunday).
    night_start: Mapped[time] = mapped_column(Time, server_default="21:00")
    night_end: Mapped[time] = mapped_column(Time, server_default="06:00")
    rest_weekday: Mapped[int] = mapped_column(Integer, server_default="7")
    below_threshold_policy: Mapped[str] = mapped_column(Text, server_default="DROP")
    no_schedule_policy: Mapped[str] = mapped_column(Text, server_default="SURPLUS_PENDING")
    holiday_work_mode: Mapped[str] = mapped_column(Text, server_default="OVERTIME")
    manager_can_correct: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    gps_policy: Mapped[str] = mapped_column(Text, server_default="ACCEPT_WITH_ANOMALY")
    gps_max_accuracy_m: Mapped[int] = mapped_column(Integer, server_default="100")
    out_of_zone_policy: Mapped[str] = mapped_column(Text, server_default="ACCEPT_WITH_ANOMALY")
    auto_exit_enabled: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    auto_exit_grace_min: Mapped[int] = mapped_column(Integer, server_default="10")
    auto_exit_confirmations: Mapped[int] = mapped_column(Integer, server_default="3")
    safety_close_policy: Mapped[str] = mapped_column(Text, server_default="PLANNED_END")
    max_shift_minutes: Mapped[int] = mapped_column(Integer, server_default="960")
    attach_early_min: Mapped[int] = mapped_column(Integer, server_default="240")
    duplicate_window_sec: Mapped[int] = mapped_column(Integer, server_default="120")
    offline_max_age_h: Mapped[int] = mapped_column(Integer, server_default="72")
    clock_drift_threshold_sec: Mapped[int] = mapped_column(Integer, server_default="300")
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class PremiumCategory(IdMixin, TimestampMixin, Base):
    """Overtime category of a rule-set version: day kind and time band → premium (BR-13)."""

    __tablename__ = "premium_category"
    __table_args__ = (
        UniqueConstraint("rule_set_id", "code", name="uq_premium_category_code"),
        UniqueConstraint("rule_set_id", "day_kind", "band", name="uq_premium_category_kind_band"),
        CheckConstraint(_in("day_kind", DAY_KINDS), name="day_kind"),
        CheckConstraint(_in("band", BANDS), name="band"),
        CheckConstraint("premium_pct >= 0", name="premium_pct"),
    )

    rule_set_id: Mapped[int] = mapped_column(
        ForeignKey("rule_set.id", ondelete="RESTRICT"), index=True
    )
    code: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text)
    day_kind: Mapped[str] = mapped_column(Text)
    band: Mapped[str] = mapped_column(Text)
    premium_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2))
