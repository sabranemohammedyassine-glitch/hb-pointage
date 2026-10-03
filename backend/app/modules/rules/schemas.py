from datetime import date, datetime, time
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.modules.org.schemas import Name, OrmOut

OvertimeMode = Literal["NET_SURPLUS", "AFTER_SCHEDULED_END"]
LateMode = Literal["FULL", "MINUS_TOLERANCE"]
OtValidation = Literal["AUTOMATIC", "REQUIRES_VALIDATION"]
GpsPolicy = Literal["ACCEPT_WITH_ANOMALY", "REFUSE"]
OutOfZonePolicy = Literal["BLOCK", "ACCEPT_WITH_ANOMALY"]
SafetyClosePolicy = Literal["PLANNED_END", "LAST_KNOWN_INSIDE", "NONE"]
BelowThresholdPolicy = Literal["DROP", "UNTRACKED"]
NoSchedulePolicy = Literal["SURPLUS_PENDING", "NORMAL"]
HolidayWorkMode = Literal["OVERTIME", "WORKED_HOLIDAY"]
DayKind = Literal["WORKDAY", "REST", "HOLIDAY"]
Band = Literal["DAY", "NIGHT"]

Minutes = Annotated[int, Field(ge=0, le=100_000)]
Code = Annotated[str, Field(pattern=r"^[A-Z][A-Z0-9_]{1,39}$")]


class RuleParams(BaseModel):
    """Every tunable parameter of a rule set; defaults are the SRS seed defaults (§4.14.1)."""

    name: Name = "Règles par défaut"
    overtime_mode: OvertimeMode = "NET_SURPLUS"
    late_mode: LateMode = "FULL"
    ot_validation: OtValidation = "REQUIRES_VALIDATION"
    validation_levels: Annotated[int, Field(ge=1, le=2)] = 1
    weekly_base_min: Minutes = 2640
    monthly_base_min: Minutes = 11460
    daily_max_normal_min: Minutes | None = None
    night_start: time = time(21, 0)
    night_end: time = time(6, 0)
    rest_weekday: Annotated[int, Field(ge=1, le=7)] = 7
    below_threshold_policy: BelowThresholdPolicy = "DROP"
    no_schedule_policy: NoSchedulePolicy = "SURPLUS_PENDING"
    holiday_work_mode: HolidayWorkMode = "OVERTIME"
    manager_can_correct: bool = False
    gps_policy: GpsPolicy = "ACCEPT_WITH_ANOMALY"
    gps_max_accuracy_m: Annotated[int, Field(ge=1, le=10_000)] = 100
    out_of_zone_policy: OutOfZonePolicy = "ACCEPT_WITH_ANOMALY"
    auto_exit_enabled: bool = True
    auto_exit_grace_min: Annotated[int, Field(ge=0, le=240)] = 10
    auto_exit_confirmations: Annotated[int, Field(ge=1, le=20)] = 3
    safety_close_policy: SafetyClosePolicy = "PLANNED_END"
    max_shift_minutes: Annotated[int, Field(ge=60, le=1440)] = 960
    attach_early_min: Annotated[int, Field(ge=0, le=720)] = 240
    duplicate_window_sec: Annotated[int, Field(ge=0, le=3600)] = 120
    offline_max_age_h: Annotated[int, Field(ge=1, le=720)] = 72
    clock_drift_threshold_sec: Annotated[int, Field(ge=0, le=86_400)] = 300


class CategoryIn(BaseModel):
    code: Code
    label: Name
    day_kind: DayKind
    band: Band
    premium_pct: Annotated[Decimal, Field(ge=0, le=500, max_digits=5, decimal_places=2)]


# BR-13 seed defaults (SRS §4.14.1). Rest days and holidays share the same rates.
DEFAULT_CATEGORIES: tuple[CategoryIn, ...] = tuple(
    CategoryIn(code=code, label=label, day_kind=kind, band=band, premium_pct=Decimal(pct))
    for code, label, kind, band, pct in (
        ("WORKDAY_DAY", "HS jour ouvrable (jour)", "WORKDAY", "DAY", "25"),
        ("WORKDAY_NIGHT", "HS jour ouvrable (nuit)", "WORKDAY", "NIGHT", "50"),
        ("REST_DAY", "HS repos hebdomadaire (jour)", "REST", "DAY", "50"),
        ("REST_NIGHT", "HS repos hebdomadaire (nuit)", "REST", "NIGHT", "100"),
        ("HOLIDAY_DAY", "HS jour férié (jour)", "HOLIDAY", "DAY", "50"),
        ("HOLIDAY_NIGHT", "HS jour férié (nuit)", "HOLIDAY", "NIGHT", "100"),
    )
)


def _check_categories(categories: list[CategoryIn]) -> None:
    codes = [c.code for c in categories]
    slots = [(c.day_kind, c.band) for c in categories]
    if len(set(codes)) != len(codes):
        raise ValueError("Category codes must be unique")
    if len(set(slots)) != len(slots):
        raise ValueError("Each day kind and band may appear only once")


class RuleSetCreate(RuleParams):
    company_id: int | None = None
    # FR-CAL-07: the version applies from this date (default: now); days from that date
    # to today are recalculated, except in locked months (T18).
    effective_from: date | None = None
    categories: list[CategoryIn] = Field(default_factory=lambda: list(DEFAULT_CATEGORIES))

    @model_validator(mode="after")
    def _categories(self) -> "RuleSetCreate":
        _check_categories(self.categories)
        return self


class RuleSetUpdate(BaseModel):
    """Partial change; the service stores it as the next version (never in place)."""

    name: Name | None = None
    overtime_mode: OvertimeMode | None = None
    late_mode: LateMode | None = None
    ot_validation: OtValidation | None = None
    validation_levels: Annotated[int, Field(ge=1, le=2)] | None = None
    weekly_base_min: Minutes | None = None
    monthly_base_min: Minutes | None = None
    daily_max_normal_min: Minutes | None = None
    night_start: time | None = None
    night_end: time | None = None
    rest_weekday: Annotated[int, Field(ge=1, le=7)] | None = None
    below_threshold_policy: BelowThresholdPolicy | None = None
    no_schedule_policy: NoSchedulePolicy | None = None
    holiday_work_mode: HolidayWorkMode | None = None
    manager_can_correct: bool | None = None
    gps_policy: GpsPolicy | None = None
    gps_max_accuracy_m: Annotated[int, Field(ge=1, le=10_000)] | None = None
    out_of_zone_policy: OutOfZonePolicy | None = None
    auto_exit_enabled: bool | None = None
    auto_exit_grace_min: Annotated[int, Field(ge=0, le=240)] | None = None
    auto_exit_confirmations: Annotated[int, Field(ge=1, le=20)] | None = None
    safety_close_policy: SafetyClosePolicy | None = None
    max_shift_minutes: Annotated[int, Field(ge=60, le=1440)] | None = None
    attach_early_min: Annotated[int, Field(ge=0, le=720)] | None = None
    duplicate_window_sec: Annotated[int, Field(ge=0, le=3600)] | None = None
    offline_max_age_h: Annotated[int, Field(ge=1, le=720)] | None = None
    clock_drift_threshold_sec: Annotated[int, Field(ge=0, le=86_400)] | None = None
    categories: list[CategoryIn] | None = None
    effective_from: date | None = None

    @model_validator(mode="after")
    def _categories(self) -> "RuleSetUpdate":
        if self.categories is not None:
            _check_categories(self.categories)
        return self


class CategoryOut(OrmOut):
    id: int
    code: str
    label: str
    day_kind: DayKind
    band: Band
    premium_pct: Decimal


class RuleSetOut(OrmOut, RuleParams):
    id: int
    company_id: int
    version: int
    name: str
    effective_from: datetime
    created_at: datetime
    current: bool = False
    categories: list[CategoryOut] = Field(default_factory=list)
