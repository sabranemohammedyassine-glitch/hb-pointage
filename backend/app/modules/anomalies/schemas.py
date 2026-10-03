from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.attendance.schemas import AnomalyOut, AttendanceDayOut
from app.modules.org.schemas import OrmOut

CorrectionAction = Literal[
    "ADD_PUNCH", "ADJUST_TIME", "NEUTRALIZE", "CHANGE_SITE", "MARK_ABSENCE", "DISMISS_ANOMALY"
]
CorrectionStatus = Literal["ACTIVE", "PENDING_HR", "REJECTED"]
AbsenceType = Literal["LEAVE", "SICK", "MISSION", "TRAINING", "OTHER"]
PunchType = Literal["IN", "OUT"]

# The fields each action needs (FR-ANO-03).
REQUIRED: dict[str, tuple[str, ...]] = {
    "ADD_PUNCH": ("event_time", "punch_type"),
    "ADJUST_TIME": ("punch_id", "event_time"),
    "NEUTRALIZE": ("punch_id",),
    "CHANGE_SITE": ("site_id",),
    "MARK_ABSENCE": (),
    "DISMISS_ANOMALY": ("anomaly_id",),
}


class ReasonIn(BaseModel):
    reason: str = Field(min_length=3, max_length=500)

    @field_validator("reason")
    @classmethod
    def _strip(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 3:
            raise ValueError("A reason is required")
        return v


class CorrectionIn(ReasonIn):
    """One correction of a day. The reason is mandatory (FR-ANO-03)."""

    action: CorrectionAction
    punch_id: int | None = None
    anomaly_id: int | None = None
    event_time: datetime | None = None
    punch_type: PunchType | None = None
    site_id: int | None = None
    absence_type: AbsenceType | None = None

    @model_validator(mode="after")
    def _fields(self) -> "CorrectionIn":
        missing = [f for f in REQUIRED[self.action] if getattr(self, f) is None]
        if missing:
            raise ValueError(f"{self.action} requires {', '.join(missing)}")
        if self.event_time is not None and self.event_time.tzinfo is None:
            raise ValueError("event_time must include a time zone offset")
        return self


class CorrectionOut(OrmOut):
    id: int
    attendance_day_id: int
    punch_id: int | None
    anomaly_id: int | None
    action: CorrectionAction
    old_value: dict[str, Any] | None
    new_value: dict[str, Any] | None
    reason: str
    status: CorrectionStatus
    user_id: int | None
    user_name: str | None = None
    reviewed_by: int | None
    reviewed_at: datetime | None
    reverted: bool
    reverted_by: int | None
    reverted_at: datetime | None
    created_at: datetime


class OtValidationOut(OrmOut):
    id: int
    level: int
    decision: Literal["APPROVE", "ADJUST", "REJECT"]
    minutes: int
    candidate_min: int
    comment: str | None
    user_id: int | None
    user_name: str | None = None
    created_at: datetime


class AuditOut(OrmOut):
    id: int
    entity: str
    entity_id: int | None
    action: str
    old_value: dict[str, Any] | None
    new_value: dict[str, Any] | None
    reason: str | None
    user_id: int | None
    user_name: str | None = None
    at: datetime


class DayPunchOut(BaseModel):
    """A raw punch of the day and its corrected (effective) version (SDD §5.5)."""

    id: int
    punch_type: PunchType
    source: str
    status: str
    event_time: datetime
    effective_time: datetime | None
    effective_type: PunchType | None
    removed: bool
    adjusted: bool
    site_id: int | None
    lat: float | None
    lng: float | None
    accuracy_m: float | None
    distance_m: float | None
    anomaly_code: str | None
    offline: bool
    mock_location: bool
    comment: str | None


class SiteGeo(BaseModel):
    id: int
    name: str
    lat: float
    lng: float
    radius_m: int


class AttendanceDayDetailOut(AttendanceDayOut):
    """Day detail (FR-DSH-05): punches, map, anomalies, corrections, validations, audit."""

    site: SiteGeo | None = None
    punches: list[DayPunchOut] = Field(default_factory=list)
    all_anomalies: list[AnomalyOut] = Field(default_factory=list)
    corrections: list[CorrectionOut] = Field(default_factory=list)
    validations: list[OtValidationOut] = Field(default_factory=list)
    audit: list[AuditOut] = Field(default_factory=list)
    validation_levels: int = 1
    manager_can_correct: bool = False


class AnomalyQueueRow(BaseModel):
    """A day with anomalies to process (FR-ANO-02)."""

    day: AttendanceDayOut
    open_count: int
    blocking_count: int
    codes: list[str]


AnomalyQueueStatus = Literal["OPEN", "RESOLVED", "DISMISSED", "AUTO_CLEARED"]
