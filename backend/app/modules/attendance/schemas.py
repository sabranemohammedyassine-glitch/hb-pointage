from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, model_validator

from app.modules.org.schemas import OrmOut

DayStatus = Literal[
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
]


class AnomalyOut(OrmOut):
    id: int
    code: str
    severity: Literal["BLOCKING", "WARNING"]
    status: Literal["OPEN", "RESOLVED", "DISMISSED", "AUTO_CLEARED"]
    punch_id: int | None
    resolved_by: int | None = None
    resolved_at: datetime | None = None
    comment: str | None = None


class AttendanceDayOut(OrmOut):
    id: int
    employee_id: int
    employee_name: str = ""
    matricule: str = ""
    work_date: date
    site_id: int | None
    schedule_id: int | None
    schedule_version: int | None
    rule_set_version: int | None
    day_kind: Literal["WORKDAY", "REST", "HOLIDAY"]
    status: DayStatus
    validation_status: str | None
    expected_in: datetime | None
    expected_out: datetime | None
    actual_in: datetime | None
    actual_out: datetime | None
    late_min: int
    late_retained_min: int
    early_min: int
    early_retained_min: int
    gross_min: int
    break_min: int
    net_min: int
    target_min: int
    normal_min: int
    surplus_net_min: int
    after_end_min: int
    ot_candidate_min: int
    untracked_surplus_min: int
    ot_retained_min: int | None
    ot_by_category: dict[str, int]
    ot_retained_by_category: dict[str, int] = Field(default_factory=dict)
    locked: bool
    computed_at: datetime
    anomalies: list[AnomalyOut] = Field(default_factory=list)


class RecalculateIn(BaseModel):
    company_id: int | None = None
    date_from: date
    date_to: date
    employee_ids: list[int] | None = None

    @model_validator(mode="after")
    def _period(self) -> "RecalculateIn":
        if self.date_to < self.date_from:
            raise ValueError("date_to must be on or after date_from")
        if (self.date_to - self.date_from).days > 92:
            raise ValueError("At most 93 days per request")
        return self


class RecalculateOut(BaseModel):
    queued: int


class PeriodTotalsOut(BaseModel):
    key: str
    start: date
    end: date
    base_min: int
    over_base_min: int
    worked_days: int
    absent_days: int
    excused_days: int
    net_min: int
    normal_min: int
    ot_candidate_min: int
    ot_retained_min: int
    late_retained_min: int
    early_retained_min: int
    ot_by_category: dict[str, int]


class TotalsOut(BaseModel):
    employee_id: int
    date_from: date
    date_to: date
    weeks: list[PeriodTotalsOut]
    months: list[PeriodTotalsOut]


class PeriodLockIn(BaseModel):
    """Locks a payroll month (FR-CAL-11). `force` locks despite open anomalies or pending
    validations."""

    company_id: int | None = None
    reason: str = Field(min_length=3, max_length=500)
    force: bool = False


class PeriodUnlockIn(BaseModel):
    company_id: int | None = None
    reason: str = Field(min_length=3, max_length=500)


class PeriodLockOut(BaseModel):
    company_id: int
    month: date
    locked_by: int | None
    locked_by_name: str | None = None
    locked_at: datetime
    days: int = 0
