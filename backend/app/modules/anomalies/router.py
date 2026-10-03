"""Anomaly queue, day detail and corrections (DE-API-07, FR-ANO-02…06, FR-DSH-05)."""

from typing import Literal

from fastapi import APIRouter, Body, Depends
from sqlalchemy import exists, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.db_errors import commit_or_conflict
from app.core.deps import ADMINS, HR, STAFF, Principal, require_roles
from app.core.errors import forbidden, not_found
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.scope import get_visible
from app.modules.anomalies import schemas as s
from app.modules.anomalies import service
from app.modules.attendance.models import Anomaly, AttendanceDay, Correction
from app.modules.reporting.filters import ReportFilters, filter_days, report_filters

router = APIRouter(tags=["anomalies"])

read = require_roles(*STAFF)
hr = require_roles(*ADMINS, HR)


@router.get("/anomalies", response_model=Page[s.AnomalyQueueRow])
def anomaly_queue(
    code: str | None = None,
    severity: Literal["BLOCKING", "WARNING"] | None = None,
    status: Literal["OPEN", "RESOLVED", "DISMISSED", "AUTO_CLEARED"] = "OPEN",
    f: ReportFilters = Depends(report_filters),
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.AnomalyQueueRow]:
    """Days with anomalies to process, oldest problems first (FR-ANO-02)."""
    match = exists().where(Anomaly.attendance_day_id == AttendanceDay.id, Anomaly.status == status)
    if code is not None:
        match = match.where(Anomaly.code == code)
    if severity is not None:
        match = match.where(Anomaly.severity == severity)
    stmt = filter_days(select(AttendanceDay).where(match), f, p)
    stmt = stmt.order_by(AttendanceDay.work_date.desc(), AttendanceDay.employee_id)
    rows, total = paginate(db, stmt, pg)
    items = [service.queue_row(db, d, status) for d in rows]
    return Page(items=items, total=total, **pg.model_dump())


@router.get("/attendance-days/{day_id}/detail", response_model=s.AttendanceDayDetailOut)
def day_detail(
    day_id: int, p: Principal = Depends(read), db: Session = Depends(get_db)
) -> s.AttendanceDayDetailOut:
    """Punches (raw and corrected), map, anomalies, corrections, validations, audit."""
    return service.detail(db, get_visible(db, p, AttendanceDay, day_id))


@router.post(
    "/attendance-days/{day_id}/corrections",
    response_model=s.AttendanceDayDetailOut,
    status_code=201,
)
def create_correction(
    day_id: int,
    body: s.CorrectionIn,
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> s.AttendanceDayDetailOut:
    """Corrects a day with a mandatory reason (FR-ANO-03/04) and recalculates it.

    HR and admins correct directly. A Manager may correct only when the rule set allows
    it, and the correction then waits for HR confirmation (FR-VAL-06).
    """
    if not (p.has(*ADMINS, HR) or p.manager_scoped):
        raise forbidden()
    day = get_visible(db, p, AttendanceDay, day_id)
    service.create(db, p, day, body)
    commit_or_conflict(db)
    return service.detail(db, day)


def _correction(db: Session, p: Principal, correction_id: int) -> Correction:
    c = db.get(Correction, correction_id)
    if c is None:
        raise not_found("Correction")
    get_visible(db, p, AttendanceDay, c.attendance_day_id)  # scope check
    return c


@router.get("/corrections", response_model=Page[s.CorrectionOut])
def list_corrections(
    status: Literal["ACTIVE", "PENDING_HR", "REJECTED"] | None = "PENDING_HR",
    f: ReportFilters = Depends(report_filters),
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.CorrectionOut]:
    """Corrections, by default those waiting for HR confirmation (FR-VAL-06)."""
    days = filter_days(select(AttendanceDay.id), f, p)
    stmt = select(Correction).where(Correction.attendance_day_id.in_(days))
    if status is not None:
        stmt = stmt.where(Correction.status == status)
    rows, total = paginate(db, stmt.order_by(Correction.id.desc()), pg)
    return Page(items=[service.correction_out(db, c) for c in rows], total=total, **pg.model_dump())


@router.post("/corrections/{correction_id}/confirm", response_model=s.CorrectionOut)
def confirm_correction(
    correction_id: int,
    body: s.ReasonIn | None = Body(None),
    p: Principal = Depends(hr),
    db: Session = Depends(get_db),
) -> s.CorrectionOut:
    """HR confirms a Manager's correction, which then applies (FR-VAL-06)."""
    c = service.confirm(db, p, _correction(db, p, correction_id), body.reason if body else None)
    commit_or_conflict(db)
    return service.correction_out(db, c)


@router.post("/corrections/{correction_id}/reject", response_model=s.CorrectionOut)
def reject_correction(
    correction_id: int,
    body: s.ReasonIn,
    p: Principal = Depends(hr),
    db: Session = Depends(get_db),
) -> s.CorrectionOut:
    c = service.reject(db, p, _correction(db, p, correction_id), body.reason)
    commit_or_conflict(db)
    return service.correction_out(db, c)


@router.post("/corrections/{correction_id}/revert", response_model=s.CorrectionOut)
def revert_correction(
    correction_id: int,
    body: s.ReasonIn,
    p: Principal = Depends(hr),
    db: Session = Depends(get_db),
) -> s.CorrectionOut:
    """Reverts an applied correction, with a reason; audited (FR-ANO-05)."""
    c = service.revert(db, p, _correction(db, p, correction_id), body.reason)
    commit_or_conflict(db)
    return service.correction_out(db, c)
