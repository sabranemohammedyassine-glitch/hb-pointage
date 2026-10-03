from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

MobileStatus = Literal["NOT_PUNCHED", "PRESENT", "EXITED", "ANOMALY"]


class TodaySite(BaseModel):
    id: int
    name: str
    city: str | None
    lat: float
    lng: float
    radius_m: int
    assignment_kind: Literal["PRINCIPAL", "TEMPORARY"]


class LastPunch(BaseModel):
    type: Literal["IN", "OUT"]
    source: str
    event_time: datetime
    site_id: int | None
    status: str


class PlannedDay(BaseModel):
    """The resolved schedule of one day, read-only for the employee (FR-MOB-02/06)."""

    date: date
    kind: Literal["WORKING", "REST", "HOLIDAY", "EXCUSED", "NONE"]
    expected_in: datetime | None = None
    expected_out: datetime | None = None
    break_minutes: int = 0
    label: str | None = None


class MobileSettings(BaseModel):
    """Rule-set parameters the app applies locally (pre-check, auto-exit)."""

    gps_policy: str
    gps_max_accuracy_m: int
    out_of_zone_policy: str
    auto_exit_enabled: bool
    auto_exit_grace_min: int
    auto_exit_confirmations: int


class OpenDay(BaseModel):
    work_date: date
    status: str
    actual_in: datetime | None
    anomalies: list[str]


class TodayOut(BaseModel):
    employee_id: int
    full_name: str
    date: date
    timezone: str
    sites: list[TodaySite]
    status: MobileStatus
    last_punch: LastPunch | None
    schedule: PlannedDay
    day: OpenDay | None
    settings: MobileSettings
    consent_at: datetime | None


class HistoryPunch(BaseModel):
    id: int
    client_uuid: str
    type: Literal["IN", "OUT"]
    source: str
    status: str
    event_time: datetime
    site_id: int | None
    site_name: str | None
    anomalies: list[str]
    offline: bool


class ContextDay(BaseModel):
    schedule: PlannedDay
    sites: list[TodaySite]


class ContextCacheOut(BaseModel):
    """What the app needs to pre-check punches offline for the next days (FR-SYN-06)."""

    generated_at: datetime
    timezone: str
    settings: MobileSettings
    days: list[ContextDay]


class ConsentOut(BaseModel):
    consent_at: datetime
