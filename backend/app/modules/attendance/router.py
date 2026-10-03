"""Attendance endpoints (DE-API-06). HR, admins and Managers (within scope) read days;
admins and HR trigger recalculations (FR-CAL-07)."""

from datetime import date

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.db_errors import commit_or_conflict
from app.core.deps import COMPANY_ADMIN, HR, STAFF, SUPER_ADMIN, Principal, require_roles
from app.core.errors import ApiError
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.scope import get_visible, resolve_company_id, scope_filter
from app.engine.aggregator import aggregate
from app.engine.types import DayResult
from app.modules.attendance import loader, periods, planner
from app.modules.attendance import schemas as s
from app.modules.attendance.models import AttendanceDay, PeriodLock
from app.modules.attendance.views import day_out
from app.modules.audit import service as audit
from app.modules.org.models import AppUser, Employee

router = APIRouter(tags=["attendance"])

read = require_roles(*STAFF)
admin_or_hr = require_roles(SUPER_ADMIN, COMPANY_ADMIN, HR)


@router.get("/attendance-days", response_model=Page[s.AttendanceDayOut])
def list_attendance_days(
    employee_id: int | None = None,
    site_id: int | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    status: s.DayStatus | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.AttendanceDayOut]:
    stmt = scope_filter(select(AttendanceDay), p, AttendanceDay)
    if employee_id is not None:
        stmt = stmt.where(AttendanceDay.employee_id == employee_id)
    if site_id is not None:
        stmt = stmt.where(AttendanceDay.site_id == site_id)
    if date_from is not None:
        stmt = stmt.where(AttendanceDay.work_date >= date_from)
    if date_to is not None:
        stmt = stmt.where(AttendanceDay.work_date <= date_to)
    if status is not None:
        stmt = stmt.where(AttendanceDay.status == status)
    stmt = stmt.order_by(AttendanceDay.work_date.desc(), AttendanceDay.employee_id)
    rows, total = paginate(db, stmt, pg)
    return Page(items=[day_out(db, r) for r in rows], total=total, **pg.model_dump())


@router.get("/attendance-days/{day_id}", response_model=s.AttendanceDayOut)
def get_attendance_day(
    day_id: int, p: Principal = Depends(read), db: Session = Depends(get_db)
) -> s.AttendanceDayOut:
    return day_out(db, get_visible(db, p, AttendanceDay, day_id))


@router.post("/attendance/recalculate", response_model=s.RecalculateOut, status_code=202)
def recalculate(
    body: s.RecalculateIn, p: Principal = Depends(admin_or_hr), db: Session = Depends(get_db)
) -> s.RecalculateOut:
    """Queues a period for recalculation (FR-CAL-07); the worker processes it."""
    company_id = resolve_company_id(p, body.company_id)
    employees = select(Employee.id).where(Employee.company_id == company_id)
    if body.employee_ids:
        employees = employees.where(Employee.id.in_(body.employee_ids))
    queued = planner.enqueue(
        db, employees, body.date_from, body.date_to, "manual recalculation", horizon=False
    )
    audit.record(
        db,
        p,
        "attendance",
        None,
        "RECALCULATE",
        new=body.model_dump(mode="json") | {"queued": queued},
        company_id=company_id,
    )
    commit_or_conflict(db)
    return s.RecalculateOut(queued=queued)


def _as_result(day: AttendanceDay) -> DayResult:
    return DayResult(
        work_date=day.work_date,
        day_kind=day.day_kind,  # type: ignore[arg-type]
        status=day.status,  # type: ignore[arg-type]
        gross_min=day.gross_min,
        net_min=day.net_min,
        normal_min=day.normal_min,
        ot_candidate_min=day.ot_candidate_min,
        ot_retained_min=day.ot_retained_min,
        late_retained_min=day.late_retained_min,
        early_retained_min=day.early_retained_min,
        ot_by_category=day.ot_by_category,
    )


@router.get("/attendance/totals", response_model=s.TotalsOut)
def totals(
    employee_id: int,
    date_from: date,
    date_to: date,
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> s.TotalsOut:
    """Weekly and monthly totals against the legal bases (FR-CAL-09)."""
    if date_to < date_from or (date_to - date_from).days > 366:
        raise ApiError(422, "INVALID_PERIOD", "Give a period of at most one year")
    emp = get_visible(db, p, Employee, employee_id)
    days = db.scalars(
        select(AttendanceDay).where(
            AttendanceDay.employee_id == emp.id,
            AttendanceDay.work_date.between(date_from, date_to),
        )
    )
    tz = loader.company_tz(db, emp)
    rules = loader.rules_for(db, emp.company_id, None, date_to, tz).rules
    result = aggregate([_as_result(d) for d in days], rules)

    def period(t: object) -> s.PeriodTotalsOut:
        return s.PeriodTotalsOut.model_validate(t, from_attributes=True)

    return s.TotalsOut(
        employee_id=emp.id,
        date_from=date_from,
        date_to=date_to,
        weeks=[period(w) for w in result.weeks],
        months=[period(m) for m in result.months],
    )


@router.get("/periods", response_model=list[s.PeriodLockOut])
def list_period_locks(
    company_id: int | None = None,
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> list[s.PeriodLockOut]:
    """Locked payroll months of the company, newest first (FR-CAL-11)."""
    cid = company_id if p.is_super_admin else p.company_id
    if cid is None:
        return []
    rows = db.execute(
        select(PeriodLock, AppUser.full_name)
        .outerjoin(AppUser, AppUser.id == PeriodLock.locked_by)
        .where(PeriodLock.company_id == cid)
        .order_by(PeriodLock.month.desc())
    ).all()
    return [
        s.PeriodLockOut(
            company_id=lock.company_id,
            month=lock.month,
            locked_by=lock.locked_by,
            locked_by_name=name,
            locked_at=lock.locked_at,
        )
        for lock, name in rows
    ]


@router.post("/periods/{month}/lock", response_model=s.PeriodLockOut, status_code=201)
def lock_period(
    month: str,
    body: s.PeriodLockIn,
    p: Principal = Depends(admin_or_hr),
    db: Session = Depends(get_db),
) -> s.PeriodLockOut:
    """Locks a month (`YYYY-MM`): its days are no longer recalculated or corrected.
    Refused while days need review or validation, unless `force` is set; audited."""
    company_id = resolve_company_id(p, body.company_id)
    row = periods.lock(db, p, company_id, month, body.reason, body.force)
    commit_or_conflict(db)
    return s.PeriodLockOut(
        company_id=row.company_id,
        month=row.month,
        locked_by=row.locked_by,
        locked_by_name=p.full_name,
        locked_at=row.locked_at,
    )


@router.post("/periods/{month}/unlock", response_model=s.RecalculateOut)
def unlock_period(
    month: str,
    body: s.PeriodUnlockIn,
    p: Principal = Depends(admin_or_hr),
    db: Session = Depends(get_db),
) -> s.RecalculateOut:
    """Reopens a month with a reason (audited) and queues it for recalculation."""
    company_id = resolve_company_id(p, body.company_id)
    queued = periods.unlock(db, p, company_id, month, body.reason)
    commit_or_conflict(db)
    return s.RecalculateOut(queued=queued)
