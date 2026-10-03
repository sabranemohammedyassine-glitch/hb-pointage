"""Dashboard and consultation endpoints (DE-API-09, FR-DSH-01…05)."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import STAFF, Principal, require_roles
from app.core.scope import get_visible
from app.modules.org.models import Employee
from app.modules.reporting import schemas as s
from app.modules.reporting import service
from app.modules.reporting.filters import ReportFilters, report_filters

router = APIRouter(tags=["reporting"])

read = require_roles(*STAFF)


@router.get("/dashboard/today", response_model=s.DashboardTodayOut)
def dashboard_today(
    f: ReportFilters = Depends(report_filters),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> s.DashboardTodayOut:
    """Today's present / absent / late / exited / anomaly counts and the anomaly days to
    process (FR-DSH-01/03). The Web app polls it every minute."""
    return service.today(db, p, f)


@router.get("/dashboard/totals", response_model=s.DashboardTotalsOut)
def dashboard_totals(
    f: ReportFilters = Depends(report_filters),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> s.DashboardTotalsOut:
    """Normal hours and overtime per category for the period, with a daily series
    (FR-DSH-04). `date_from` and `date_to` are required (at most one year)."""
    return service.period_totals(db, p, f)


@router.get("/employees/{employee_id}/history", response_model=s.HistoryOut)
def employee_history(
    employee_id: int,
    date_from: date,
    date_to: date,
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> s.HistoryOut:
    """Daily detail and weekly/monthly totals of one employee (FR-DSH-05, FR-CAL-09)."""
    emp = get_visible(db, p, Employee, employee_id)
    return service.history(db, p, emp, date_from, date_to)
