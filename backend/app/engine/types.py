"""Engine data types (SDD §4.3). Immutable inputs in, immutable results out; no I/O.

Conventions used by every engine module:
- instants are timezone-aware datetimes; business dates are local `date`s (DR-05);
- durations are whole minutes; instants are floored to the minute first (decision 1 of
  the sprint 2 plan);
- weekdays are ISO numbers, 1 = Monday … 7 = Sunday.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import Literal

PunchType = Literal["IN", "OUT"]
DayKind = Literal["WORKDAY", "REST", "HOLIDAY"]
Band = Literal["DAY", "NIGHT"]
ResolvedKind = Literal["WORKING", "REST", "HOLIDAY", "EXCUSED"]
Source = Literal["ABSENCE", "EXCEPTION", "EMPLOYEE", "TEAM", "SITE", "SITE_DEFAULT"]
DayStatus = Literal[
    "SCHEDULED", "PRESENT", "ABSENT", "EXCUSED", "OFF", "TO_REVIEW", "VALID", "PENDING_VALIDATION"
]
ValidationStatus = Literal["NOT_REQUIRED", "PENDING"]

# SDD §8.2: anomalies that stop a day from being valid until someone reviews it.
BLOCKING_CODES = frozenset(
    {
        "MISSING_IN",
        "MISSING_OUT",
        "UNCLOSED",
        "INCOHERENT_SEQUENCE",
        "AUTO_EXIT_UNCERTAIN",
        "ABSENT",
    }
)

# Anomalies carried by the punch itself (stored in `punch.anomaly_code` at ingest) and
# copied into the day it attaches to. Sequence codes are left out: pairing recomputes them.
PUNCH_FLAGS = frozenset(
    {
        "OUT_OF_ZONE",
        "GPS_UNAVAILABLE",
        "GPS_INACCURATE",
        "MOCK_LOCATION",
        "CLOCK_DRIFT",
        "OFFLINE_LATE_SYNC",
        "AUTO_EXIT_UNCERTAIN",
        "UNCLOSED",
    }
)


@dataclass(frozen=True)
class Category:
    code: str
    day_kind: DayKind
    band: Band
    premium_pct: Decimal


DEFAULT_CATEGORIES: tuple[Category, ...] = (
    Category("WORKDAY_DAY", "WORKDAY", "DAY", Decimal(25)),
    Category("WORKDAY_NIGHT", "WORKDAY", "NIGHT", Decimal(50)),
    Category("REST_DAY", "REST", "DAY", Decimal(50)),
    Category("REST_NIGHT", "REST", "NIGHT", Decimal(100)),
    Category("HOLIDAY_DAY", "HOLIDAY", "DAY", Decimal(50)),
    Category("HOLIDAY_NIGHT", "HOLIDAY", "NIGHT", Decimal(100)),
)


@dataclass(frozen=True)
class Rules:
    """The calculation parameters of one rule-set version (defaults: SRS §4.14.1)."""

    rule_set_id: int | None = None
    version: int | None = None
    overtime_mode: Literal["NET_SURPLUS", "AFTER_SCHEDULED_END"] = "NET_SURPLUS"
    late_mode: Literal["FULL", "MINUS_TOLERANCE"] = "FULL"
    ot_validation: Literal["AUTOMATIC", "REQUIRES_VALIDATION"] = "REQUIRES_VALIDATION"
    weekly_base_min: int = 2640
    monthly_base_min: int = 11460
    daily_max_normal_min: int | None = None
    night_start: time = time(21, 0)
    night_end: time = time(6, 0)
    rest_weekday: int = 7
    below_threshold_policy: Literal["DROP", "UNTRACKED"] = "DROP"
    no_schedule_policy: Literal["SURPLUS_PENDING", "NORMAL"] = "SURPLUS_PENDING"
    holiday_work_mode: Literal["OVERTIME", "WORKED_HOLIDAY"] = "OVERTIME"
    max_shift_minutes: int = 960
    attach_early_min: int = 240
    duplicate_window_sec: int = 120
    categories: tuple[Category, ...] = DEFAULT_CATEGORIES


@dataclass(frozen=True)
class DaySpec:
    """What a schedule (or an exception) says about one day (FR-PLN-02)."""

    working: bool
    start_time: time | None = None
    end_time: time | None = None
    arrival_window_end: time | None = None  # VARIABLE only
    target_minutes: int | None = None  # VARIABLE only
    break_mode: Literal["NONE", "FIXED", "RULE"] = "FIXED"
    break_minutes: int = 0
    break_min_presence: int | None = None
    tol_late_min: int = 0
    tol_early_min: int = 0
    ot_threshold_min: int = 0
    max_close_time: time | None = None  # safety close limit (FR-EXT-05)


@dataclass(frozen=True)
class SchedulePlan:
    """A schedule and its day grid, keyed by ISO weekday or, for SHIFT, rotation slot."""

    id: int
    version: int
    schedule_type: Literal["FIXED", "VARIABLE", "SHIFT", "SITE_DEFAULT", "EXCEPTION"]
    days: Mapping[int, DaySpec]
    rotation_slots: int | None = None
    rotation_slot_days: int | None = None
    name: str = ""
    rule_set_id: int | None = None  # optional override of the company rule set


@dataclass(frozen=True)
class PlanAssignment:
    """A schedule applying over [valid_from, valid_to] (None = open-ended)."""

    plan: SchedulePlan
    valid_from: date
    valid_to: date | None = None
    rotation_anchor: date | None = None

    def covers(self, day: date) -> bool:
        return self.valid_from <= day and (self.valid_to is None or day <= self.valid_to)


@dataclass(frozen=True)
class AbsencePeriod:
    date_from: date
    date_to: date
    absence_type: str


@dataclass(frozen=True)
class ResolverContext:
    """Everything the resolver needs for one employee, loaded by the attendance service.

    Team and site assignments are already intersected with the employee's membership and
    site-assignment periods; each tuple is in precedence order (FR-PLN-05).
    """

    tz: str
    employee: tuple[PlanAssignment, ...] = ()
    team: tuple[PlanAssignment, ...] = ()
    site: tuple[PlanAssignment, ...] = ()
    site_default: tuple[PlanAssignment, ...] = ()
    exceptions: Mapping[date, DaySpec] = field(default_factory=dict)
    absences: tuple[AbsencePeriod, ...] = ()
    holidays: Mapping[date, str] = field(default_factory=dict)


@dataclass(frozen=True)
class ResolvedDay:
    """The schedule that applies to one employee on one work date (DE-ENG-01)."""

    work_date: date
    kind: ResolvedKind
    source: Source
    tz: str
    schedule_id: int | None = None
    schedule_version: int | None = None
    expected_in: datetime | None = None
    expected_out: datetime | None = None
    # Lateness reference: expected_in, or the end of the arrival window (VARIABLE).
    late_ref: datetime | None = None
    variable: bool = False
    target_min: int = 0
    spec: DaySpec | None = None
    label: str | None = None

    @property
    def working(self) -> bool:
        return self.kind == "WORKING"


@dataclass(frozen=True)
class EnginePunch:
    id: int
    punch_type: PunchType
    at: datetime
    flags: tuple[str, ...] = ()  # PUNCH_FLAGS raised at ingest

    def __post_init__(self) -> None:
        # Normalised to UTC: comparisons within one ZoneInfo ignore clock changes.
        object.__setattr__(self, "at", self.at.astimezone(UTC))


@dataclass(frozen=True)
class Pair:
    punch_in: EnginePunch
    punch_out: EnginePunch


@dataclass(frozen=True)
class Anomaly:
    code: str
    punch_id: int | None = None

    @property
    def blocking(self) -> bool:
        return self.code in BLOCKING_CODES

    @property
    def key(self) -> tuple[str, int | None]:
        return (self.code, self.punch_id)


@dataclass(frozen=True)
class CorrectionOp:
    """One correction applied over a raw punch (SDD §5.5, FR-ANO-04).

    `DROP` removes the punch from the effective list (neutralised, or added by a correction
    that is reverted or not confirmed yet); `ADJUST` moves it to `at`, optionally changing
    its type.
    """

    punch_id: int
    action: Literal["DROP", "ADJUST"]
    at: datetime | None = None
    punch_type: PunchType | None = None


@dataclass(frozen=True)
class DayInput:
    """Engine input for one (employee, work date); hashed into `input_hash` (FR-CAL-08)."""

    work_date: date
    tz: str
    resolved: ResolvedDay | None
    punches: tuple[EnginePunch, ...]
    rules: Rules
    holidays: frozenset[date] = frozenset()
    # Instant of the calculation: decides whether an open or empty day is still running.
    as_of: datetime | None = None
    # Anomalies an HR user dismissed (FR-ANO-03): they no longer block the day.
    dismissed: frozenset[tuple[str, int | None]] = frozenset()

    def __post_init__(self) -> None:
        if self.as_of is not None:
            object.__setattr__(self, "as_of", self.as_of.astimezone(UTC))


@dataclass(frozen=True)
class DayResult:
    """Every FR-CAL-02 value of an attendance day."""

    work_date: date
    day_kind: DayKind
    status: DayStatus
    expected_in: datetime | None = None
    expected_out: datetime | None = None
    actual_in: datetime | None = None
    actual_out: datetime | None = None
    late_min: int = 0
    late_retained_min: int = 0
    early_min: int = 0
    early_retained_min: int = 0
    gross_min: int = 0
    break_min: int = 0
    net_min: int = 0
    target_min: int = 0
    normal_min: int = 0
    surplus_net_min: int = 0
    after_end_min: int = 0
    ot_candidate_min: int = 0
    untracked_surplus_min: int = 0
    ot_retained_min: int | None = None
    ot_by_category: Mapping[str, int] = field(default_factory=dict)
    validation_status: ValidationStatus = "NOT_REQUIRED"
    anomalies: tuple[Anomaly, ...] = ()
