"""Punch contract (SDD §6.3)."""

from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, Field, model_validator

PunchType = Literal["IN", "OUT"]
PunchResult = Literal["ACCEPTED", "ACCEPTED_WITH_ANOMALY", "DUPLICATE", "REJECTED"]


class AutoExitMeta(BaseModel):
    """How the app concluded an automatic exit (SDD §6.3, §9.4)."""

    first_out_at_mono_ms: int = Field(ge=0)
    confirmations: int = Field(ge=0)
    max_accuracy_m: float | None = Field(default=None, ge=0)
    grace_min: int = Field(ge=0)
    certain: bool
    # Monotonic clock when an online punch was sent: places `first_out` in server time.
    sent_at_mono_ms: int | None = Field(default=None, ge=0)


class PunchIn(BaseModel):
    client_uuid: UUID
    type: PunchType
    # Server-created sources (AUTO_SAFETY_CLOSE, HR_CORRECTION) are never accepted here.
    source: Literal["MANUAL", "AUTO_GEOFENCE"] = "MANUAL"
    device_time: AwareDatetime
    mono_ms: int | None = Field(default=None, ge=0)
    boot_count: int | None = Field(default=None, ge=0)
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0)
    mock_location: bool = False
    site_id_hint: int | None = None
    auto_exit_meta: AutoExitMeta | None = None

    @model_validator(mode="after")
    def _lat_lng_together(self) -> "PunchIn":
        if (self.lat is None) != (self.lng is None):
            raise ValueError("lat and lng must be sent together")
        if self.source == "AUTO_GEOFENCE" and self.type != "OUT":
            raise ValueError("an automatic punch is always an OUT")
        return self


class SiteRef(BaseModel):
    id: int
    name: str


class DaySummary(BaseModel):
    """The attendance day the punch was attached to, after recalculation."""

    work_date: date
    status: str
    expected_in: datetime | None = None
    expected_out: datetime | None = None


class PunchOut(BaseModel):
    punch_id: int
    result: PunchResult
    duplicate: bool = False
    type: PunchType
    source: str
    event_time: datetime
    offline: bool = False
    site: SiteRef | None
    distance_m: float | None
    anomalies: list[str]
    day: DaySummary | None = None


class SyncIn(BaseModel):
    """Offline queue upload (FR-SYN-02…05). Items are processed in the order sent."""

    items: list[PunchIn] = Field(min_length=1, max_length=200)
    sync_mono_ms: int = Field(ge=0)
    sync_boot_count: int | None = Field(default=None, ge=0)
    sync_device_time: AwareDatetime | None = None


class SyncItemOut(BaseModel):
    client_uuid: UUID
    result: PunchResult
    punch: PunchOut | None = None
    error_code: str | None = None
    error: str | None = None


class SyncOut(BaseModel):
    items: list[SyncItemOut]


class PunchRow(BaseModel):
    """Raw punch as listed for staff (FR-DSH-05, `GET /punches`)."""

    model_config = {"from_attributes": True}

    id: int
    employee_id: int
    employee_name: str = ""
    matricule: str = ""
    site_id: int | None
    site_name: str | None = None
    device_id: int | None
    punch_type: PunchType
    source: str
    status: str
    event_time: datetime
    server_received_at: datetime
    device_time: datetime | None
    lat: float | None
    lng: float | None
    accuracy_m: float | None
    distance_m: float | None
    anomaly_code: str | None
    offline: bool
    mock_location: bool
    auto_exit_meta: dict[str, object] | None


class RejectedRow(BaseModel):
    """Refused punch attempt (FR-PNT-10, `GET /punches/rejected`)."""

    model_config = {"from_attributes": True}

    id: int
    employee_id: int
    employee_name: str = ""
    matricule: str = ""
    client_uuid: UUID | None
    punch_type: str
    site_id: int | None
    site_name: str | None = None
    device_id: int | None
    attempted_at: datetime
    device_time: datetime | None
    lat: float | None
    lng: float | None
    accuracy_m: float | None
    distance_m: float | None
    mock_location: bool
    reason: str
