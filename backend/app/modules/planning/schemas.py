from datetime import date, datetime, time
from typing import Annotated, Literal

from pydantic import BaseModel, Field, model_validator

from app.modules.org.schemas import Name, OptText, OrmOut, _check_period

ScheduleType = Literal["FIXED", "VARIABLE", "SHIFT", "SITE_DEFAULT", "EXCEPTION"]
BreakMode = Literal["NONE", "FIXED", "RULE"]
TargetType = Literal["EMPLOYEE", "TEAM", "SITE"]
AbsenceType = Literal["LEAVE", "SICK", "MISSION", "TRAINING", "OTHER"]

Minutes = Annotated[int, Field(ge=0, le=1440)]


# --- Schedules (FR-PLN-01/02) -------------------------------------------------


class ScheduleDayIn(BaseModel):
    """A weekday (ISO 1 = Monday … 7 = Sunday) or, for SHIFT, a rotation slot."""

    weekday: Annotated[int, Field(ge=1, le=7)] | None = None
    rotation_index: Annotated[int, Field(ge=0, le=365)] | None = None
    working: bool = True
    start_time: time | None = None
    end_time: time | None = None
    arrival_window_end: time | None = None
    target_minutes: Minutes | None = None
    break_mode: BreakMode = "FIXED"
    break_minutes: Minutes = 0
    break_min_presence: Minutes | None = None
    tol_late_min: Minutes = 0
    tol_early_min: Minutes = 0
    ot_threshold_min: Minutes = 0
    max_close_time: time | None = None

    @model_validator(mode="after")
    def _consistent(self) -> "ScheduleDayIn":
        if (self.weekday is None) == (self.rotation_index is None):
            raise ValueError("Set exactly one of weekday or rotation_index")
        if self.working and (self.start_time is None or self.end_time is None):
            raise ValueError("A working day needs start_time and end_time")
        if self.break_mode == "RULE" and self.break_min_presence is None:
            raise ValueError("break_mode RULE needs break_min_presence")
        return self


def check_days(schedule_type: str, rotation_slots: int | None, days: list[ScheduleDayIn]) -> None:
    """Per-type rules of the day grid; raises ValueError (→ 422)."""
    if schedule_type == "SHIFT":
        if any(d.rotation_index is None for d in days):
            raise ValueError("SHIFT days are rotation slots (rotation_index)")
        indexes = [d.rotation_index for d in days if d.rotation_index is not None]
        if rotation_slots is None or sorted(indexes) != list(range(rotation_slots)):
            raise ValueError("SHIFT needs exactly one day per rotation slot 0…rotation_slots-1")
    else:
        weekdays = [d.weekday for d in days]
        if None in weekdays:
            raise ValueError("Days are weekdays (1 = Monday … 7 = Sunday)")
        if len(set(weekdays)) != len(weekdays):
            raise ValueError("Each weekday may appear only once")
    for d in days:
        if not d.working:
            continue
        if schedule_type == "VARIABLE":
            if d.arrival_window_end is None or d.target_minutes is None:
                raise ValueError("VARIABLE days need arrival_window_end and target_minutes")
            if d.start_time and d.arrival_window_end < d.start_time:
                raise ValueError("arrival_window_end must be after start_time")


class ScheduleCreate(BaseModel):
    company_id: int | None = None
    name: Name
    schedule_type: ScheduleType
    rule_set_id: int | None = None
    rotation_slots: Annotated[int, Field(ge=1, le=366)] | None = None
    rotation_slot_days: Annotated[int, Field(ge=1, le=31)] | None = None
    days: list[ScheduleDayIn] = []

    @model_validator(mode="after")
    def _shape(self) -> "ScheduleCreate":
        if self.schedule_type == "SHIFT":
            if self.rotation_slots is None or self.rotation_slot_days is None:
                raise ValueError("SHIFT needs rotation_slots and rotation_slot_days")
        elif self.rotation_slots is not None or self.rotation_slot_days is not None:
            raise ValueError("Only SHIFT schedules have a rotation")
        if self.days:
            check_days(self.schedule_type, self.rotation_slots, self.days)
        return self


class ScheduleUpdate(BaseModel):
    name: Name | None = None
    rule_set_id: int | None = None


class ScheduleDayOut(OrmOut, ScheduleDayIn):
    id: int


class ScheduleOut(OrmOut):
    id: int
    company_id: int
    name: str
    schedule_type: ScheduleType
    rule_set_id: int | None
    version: int
    rotation_slots: int | None
    rotation_slot_days: int | None
    active: bool
    created_at: datetime
    days: list[ScheduleDayOut] = Field(default_factory=list)


# --- Schedule assignments (FR-PLN-04) -----------------------------------------


class ScheduleAssignmentCreate(BaseModel):
    schedule_id: int
    target_type: TargetType
    target_id: int
    valid_from: date
    valid_to: date | None = None
    rotation_anchor: date | None = None

    @model_validator(mode="after")
    def _period(self) -> "ScheduleAssignmentCreate":
        _check_period(self.valid_from, self.valid_to)
        return self


class ScheduleAssignmentUpdate(BaseModel):
    """Only the end date can change; to switch schedules, close and create a new one."""

    valid_to: date | None


class ScheduleAssignmentOut(OrmOut):
    id: int
    schedule_id: int
    schedule_name: str
    target_type: TargetType
    target_id: int
    target_name: str
    valid_from: date
    valid_to: date | None
    rotation_anchor: date | None


# --- Exceptions (FR-PLN-01 EXCEPTION, FR-PLN-05) ------------------------------


class ScheduleExceptionBase(BaseModel):
    working: bool = True
    start_time: time | None = None
    end_time: time | None = None
    break_minutes: Minutes = 0
    tol_late_min: Minutes = 0
    tol_early_min: Minutes = 0
    reason: OptText = None


class ScheduleExceptionCreate(ScheduleExceptionBase):
    employee_id: int | None = None
    team_id: int | None = None
    day: date

    @model_validator(mode="after")
    def _shape(self) -> "ScheduleExceptionCreate":
        if (self.employee_id is None) == (self.team_id is None):
            raise ValueError("Set exactly one of employee_id or team_id")
        if self.working and (self.start_time is None or self.end_time is None):
            raise ValueError("A working exception needs start_time and end_time")
        return self


class ScheduleExceptionUpdate(BaseModel):
    working: bool | None = None
    start_time: time | None = None
    end_time: time | None = None
    break_minutes: Minutes | None = None
    tol_late_min: Minutes | None = None
    tol_early_min: Minutes | None = None
    reason: OptText = None


class ScheduleExceptionOut(OrmOut, ScheduleExceptionBase):
    id: int
    company_id: int
    employee_id: int | None
    team_id: int | None
    day: date
    active: bool


# --- Absences and holidays (FR-PLN-06) ----------------------------------------


class AbsenceCreate(BaseModel):
    employee_id: int
    absence_type: AbsenceType
    date_from: date
    date_to: date
    comment: OptText = None

    @model_validator(mode="after")
    def _period(self) -> "AbsenceCreate":
        _check_period(self.date_from, self.date_to)
        return self


class AbsenceUpdate(BaseModel):
    absence_type: AbsenceType | None = None
    date_from: date | None = None
    date_to: date | None = None
    comment: OptText = None


class AbsenceOut(OrmOut):
    id: int
    company_id: int
    employee_id: int
    absence_type: AbsenceType
    date_from: date
    date_to: date
    comment: str | None
    active: bool


class HolidayCreate(BaseModel):
    company_id: int | None = None
    day: date
    label: Name


class HolidayUpdate(BaseModel):
    day: date | None = None
    label: Name | None = None


class HolidayOut(OrmOut):
    id: int
    company_id: int
    day: date
    label: str
    active: bool


class HolidayCopy(BaseModel):
    """Copies the active holidays of `from_year` to `to_year` (same month/day).

    Religious holidays move every year: they are copied too and must then be
    confirmed or corrected by an admin (SRS §10.4 point 5).
    """

    company_id: int | None = None
    from_year: Annotated[int, Field(ge=2000, le=2100)]
    to_year: Annotated[int, Field(ge=2000, le=2100)]


# --- Resolved schedule preview (FR-PLN-08, DE-WEB-04) ---------------------------


class ResolvedDayOut(BaseModel):
    day: date
    kind: Literal["WORKING", "REST", "HOLIDAY", "EXCUSED", "NO_SCHEDULE"]
    source: Literal["ABSENCE", "EXCEPTION", "EMPLOYEE", "TEAM", "SITE", "SITE_DEFAULT"] | None
    schedule_id: int | None
    schedule_name: str | None
    expected_in: datetime | None
    expected_out: datetime | None
    target_minutes: int
    break_minutes: int
    label: str | None
