from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    model_validator,
)

from app.core.timeutil import is_valid_timezone

SiteType = Literal[
    "HEAD_OFFICE", "AGENCY", "DEPOT", "CONSTRUCTION_SITE", "OPERATIONAL_UNIT", "RESIDENCE"
]
OutOfZonePolicy = Literal["BLOCK", "ACCEPT_WITH_ANOMALY"]
AssignmentKind = Literal["PRINCIPAL", "TEMPORARY"]
Role = Literal["SUPER_ADMIN", "COMPANY_ADMIN", "HR", "MANAGER"]
ScopeType = Literal["SITE", "TEAM"]

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
OptText = Annotated[str | None, StringConstraints(strip_whitespace=True, max_length=500)]
Pin = Annotated[str, StringConstraints(pattern=r"^\d{4,12}$")]
Password = Annotated[str, StringConstraints(min_length=10, max_length=256)]


def _tz(value: str) -> str:
    if not is_valid_timezone(value):
        raise ValueError(f"Unknown IANA time zone: {value}")
    return value


TimeZone = Annotated[str, AfterValidator(_tz)]


class OrmOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Ref(BaseModel):
    id: int
    name: str


def _check_period(valid_from: date | None, valid_to: date | None) -> None:
    if valid_from and valid_to and valid_to < valid_from:
        raise ValueError("valid_to must be on or after valid_from")


# --- Companies (FR-ORG-01) -------------------------------------------------


class CompanyCreate(BaseModel):
    name: Name
    ice: OptText = None
    rc: OptText = None
    timezone: TimeZone = "Africa/Casablanca"


class CompanyUpdate(BaseModel):
    name: Name | None = None
    ice: OptText = None
    rc: OptText = None
    timezone: TimeZone | None = None


class CompanyOut(OrmOut):
    id: int
    name: str
    ice: str | None
    rc: str | None
    timezone: str
    active: bool
    created_at: datetime


# --- Sites (FR-ORG-02) -----------------------------------------------------


class SiteBase(BaseModel):
    city: OptText = None
    address: OptText = None
    out_of_zone_policy: OutOfZonePolicy | None = None


class SiteCreate(SiteBase):
    company_id: int | None = None
    name: Name
    site_type: SiteType
    lat: float = Field(ge=-90, le=90)
    lng: float = Field(ge=-180, le=180)
    radius_m: int = Field(ge=10, le=10_000)
    timezone: TimeZone = "Africa/Casablanca"


class SiteUpdate(SiteBase):
    name: Name | None = None
    site_type: SiteType | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lng: float | None = Field(default=None, ge=-180, le=180)
    radius_m: int | None = Field(default=None, ge=10, le=10_000)
    timezone: TimeZone | None = None


class SiteOut(OrmOut):
    id: int
    company_id: int
    name: str
    city: str | None
    address: str | None
    site_type: SiteType
    lat: float
    lng: float
    radius_m: int
    timezone: str
    out_of_zone_policy: OutOfZonePolicy | None
    active: bool


# --- Employees (FR-ORG-03, FR-AUT-07) --------------------------------------


class EmployeeBase(BaseModel):
    job_title: OptText = None
    department: OptText = None
    hire_date: date | None = None
    email: EmailStr | None = None
    phone: OptText = None


class EmployeeCreate(EmployeeBase):
    company_id: int | None = None
    matricule: Name
    last_name: Name
    first_name: Name
    mobile_login: Name | None = None
    pin: Pin | None = Field(default=None, description="Generated when omitted")
    principal_site_id: int | None = Field(
        default=None, description="Creates a PRINCIPAL assignment to this site"
    )
    principal_from: date | None = Field(
        default=None, description="Start of that assignment (default: hire date, else today)"
    )


class EmployeeUpdate(EmployeeBase):
    matricule: Name | None = None
    last_name: Name | None = None
    first_name: Name | None = None
    mobile_login: Name | None = None


class EmployeeOut(OrmOut):
    id: int
    company_id: int
    matricule: str
    last_name: str
    first_name: str
    job_title: str | None
    department: str | None
    hire_date: date | None
    email: str | None
    phone: str | None
    mobile_login: str | None
    has_pin: bool
    active: bool
    principal_site: Ref | None = None


class EmployeeCreated(EmployeeOut):
    generated_pin: str | None = Field(
        default=None, description="Shown once, only when the server generated the PIN"
    )


class CredentialsResetIn(BaseModel):
    mobile_login: Name | None = None
    pin: Pin | None = None


class CredentialsOut(BaseModel):
    mobile_login: str
    pin: str


# --- Assignments (FR-ORG-04/05) --------------------------------------------


class AssignmentCreate(BaseModel):
    site_id: int
    kind: AssignmentKind
    valid_from: date
    valid_to: date | None = None

    @model_validator(mode="after")
    def _period(self) -> "AssignmentCreate":
        _check_period(self.valid_from, self.valid_to)
        return self


class AssignmentUpdate(BaseModel):
    """Only the end date can change; to move an employee, close and create a new one."""

    valid_to: date | None


class AssignmentOut(OrmOut):
    id: int
    employee_id: int
    site_id: int
    site_name: str
    kind: AssignmentKind
    valid_from: date
    valid_to: date | None


# --- Teams (FR-ORG-06) -----------------------------------------------------


class TeamCreate(BaseModel):
    company_id: int | None = None
    name: Name
    site_id: int | None = None


class TeamUpdate(BaseModel):
    name: Name | None = None
    site_id: int | None = None


class TeamOut(OrmOut):
    id: int
    company_id: int
    name: str
    site_id: int | None
    active: bool


class MemberCreate(BaseModel):
    employee_id: int
    valid_from: date
    valid_to: date | None = None

    @model_validator(mode="after")
    def _period(self) -> "MemberCreate":
        _check_period(self.valid_from, self.valid_to)
        return self


class MemberUpdate(BaseModel):
    valid_to: date | None


class MemberOut(BaseModel):
    id: int
    team_id: int
    employee_id: int
    matricule: str
    employee_name: str
    valid_from: date
    valid_to: date | None


# --- Users and manager scopes (FR-AUT-03, FR-ORG-07) -----------------------


class UserCreate(BaseModel):
    company_id: int | None = None
    email: EmailStr
    full_name: Name
    password: Password
    roles: list[Role] = Field(min_length=1)
    employee_id: int | None = None


class UserUpdate(BaseModel):
    full_name: Name | None = None
    password: Password | None = None
    roles: list[Role] | None = Field(default=None, min_length=1)
    employee_id: int | None = None


class UserOut(OrmOut):
    id: int
    company_id: int | None
    email: str
    full_name: str
    roles: list[Role]
    employee_id: int | None
    active: bool


class ScopeItem(BaseModel):
    scope_type: ScopeType
    scope_id: int


class ScopesIn(BaseModel):
    items: list[ScopeItem]


class ScopeOut(ScopeItem):
    name: str
