"""Shared report filters (FR-DSH-02, FR-EXP-02): company, site, team, department,
employee and period, applied on top of the caller's data scope (DE-SEC-03)."""

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from fastapi import Query
from sqlalchemy import Select, exists, or_, select

from app.core.deps import Principal
from app.core.errors import ApiError, forbidden
from app.core.scope import scope_filter
from app.modules.attendance.models import AttendanceDay
from app.modules.org.models import Employee, TeamMember

MAX_PERIOD_DAYS = 366


@dataclass(frozen=True)
class ReportFilters:
    company_id: int | None = None
    site_id: int | None = None
    team_id: int | None = None
    department: str | None = None
    employee_id: int | None = None
    date_from: date | None = None
    date_to: date | None = None

    def as_dict(self) -> dict[str, Any]:
        """The filters that are set, JSON-safe (export metadata, audit)."""
        return {
            k: (v.isoformat() if isinstance(v, date) else v)
            for k, v in asdict(self).items()
            if v is not None
        }

    def period(self) -> tuple[date, date]:
        """The period, required and at most one year (exports, totals)."""
        if self.date_from is None or self.date_to is None:
            raise ApiError(422, "PERIOD_REQUIRED", "date_from and date_to are required")
        if self.date_to < self.date_from or (self.date_to - self.date_from).days >= MAX_PERIOD_DAYS:
            raise ApiError(422, "INVALID_PERIOD", "Give a period of at most one year")
        return self.date_from, self.date_to


def report_filters(
    company_id: int | None = None,
    site_id: int | None = None,
    team_id: int | None = None,
    department: str | None = Query(None, max_length=100),
    employee_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> ReportFilters:
    return ReportFilters(company_id, site_id, team_id, department, employee_id, date_from, date_to)


def filter_days(stmt: Select[Any], f: ReportFilters, p: Principal) -> Select[Any]:
    """Applies the scope and the filters to a select over `AttendanceDay`."""
    stmt = scope_filter(stmt, p, AttendanceDay)
    if f.company_id is not None:
        if not p.is_super_admin and f.company_id != p.company_id:
            raise forbidden("Cannot read another company")
        stmt = stmt.where(
            AttendanceDay.employee_id.in_(
                select(Employee.id).where(Employee.company_id == f.company_id)
            )
        )
    if f.site_id is not None:
        stmt = stmt.where(AttendanceDay.site_id == f.site_id)
    if f.team_id is not None:
        stmt = stmt.where(
            exists().where(
                TeamMember.employee_id == AttendanceDay.employee_id,
                TeamMember.team_id == f.team_id,
                TeamMember.valid_from <= AttendanceDay.work_date,
                or_(TeamMember.valid_to.is_(None), TeamMember.valid_to >= AttendanceDay.work_date),
            )
        )
    if f.department:
        stmt = stmt.where(
            AttendanceDay.employee_id.in_(
                select(Employee.id).where(Employee.department == f.department)
            )
        )
    if f.employee_id is not None:
        stmt = stmt.where(AttendanceDay.employee_id == f.employee_id)
    if f.date_from is not None:
        stmt = stmt.where(AttendanceDay.work_date >= f.date_from)
    if f.date_to is not None:
        stmt = stmt.where(AttendanceDay.work_date <= f.date_to)
    return stmt
