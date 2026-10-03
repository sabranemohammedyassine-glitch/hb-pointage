from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import ADMINS, HR, MANAGER, Principal, require_employee, require_roles
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.scope import scope_filter
from app.modules.org.models import Employee, Site
from app.modules.punch import service
from app.modules.punch.models import Punch, RejectedPunchAttempt
from app.modules.punch.schemas import (
    PunchIn,
    PunchOut,
    PunchRow,
    PunchType,
    RejectedRow,
    SyncIn,
    SyncOut,
)

router = APIRouter(prefix="/punches", tags=["punch"])


@router.post(
    "",
    response_model=PunchOut,
    status_code=status.HTTP_201_CREATED,
    responses={
        200: {"model": PunchOut, "description": "Idempotent replay or debounced duplicate"},
        422: {"description": "REJECTED: NO_ASSIGNMENT, OUT_OF_ZONE, GPS_UNAVAILABLE, …"},
    },
)
def create_punch(
    body: PunchIn,
    response: Response,
    p: Principal = Depends(require_employee),
    db: Session = Depends(get_db),
) -> PunchOut:
    """Single online punch (FR-PNT-03…11, BR-20…24)."""
    out, created = service.ingest(db, p, body)
    if not created:
        response.status_code = status.HTTP_200_OK
    return out


@router.post("/sync", response_model=SyncOut)
def sync_punches(
    body: SyncIn,
    p: Principal = Depends(require_employee),
    db: Session = Depends(get_db),
) -> SyncOut:
    """Offline queue upload with a result per item (FR-SYN-02…05)."""
    return service.sync_batch(db, p, body)


@router.get("", response_model=Page[PunchRow])
def list_punches(
    employee_id: int | None = None,
    site_id: int | None = None,
    source: str | None = None,
    punch_type: PunchType | None = None,
    anomalies_only: bool = False,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    mock_only: bool = False,
    offline_only: bool = False,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(require_roles(*ADMINS, HR, MANAGER)),
    db: Session = Depends(get_db),
) -> Page[PunchRow]:
    """Raw punches, newest first (SDD §6.2), within the caller's scope."""
    stmt = scope_filter(select(Punch), p, Punch)
    if employee_id is not None:
        stmt = stmt.where(Punch.employee_id == employee_id)
    if site_id is not None:
        stmt = stmt.where(Punch.site_id == site_id)
    if source is not None:
        stmt = stmt.where(Punch.source == source)
    if punch_type is not None:
        stmt = stmt.where(Punch.punch_type == punch_type)
    if anomalies_only:
        stmt = stmt.where(Punch.anomaly_code.is_not(None))
    if mock_only:
        stmt = stmt.where(Punch.mock_location)
    if offline_only:
        stmt = stmt.where(Punch.offline)
    if date_from is not None:
        stmt = stmt.where(Punch.event_time >= date_from)
    if date_to is not None:
        stmt = stmt.where(Punch.event_time < date_to)
    rows, total = paginate(db, stmt.order_by(Punch.event_time.desc(), Punch.id.desc()), pg)
    items = _named(db, rows, [PunchRow.model_validate(r) for r in rows])
    return Page(items=items, total=total, **pg.model_dump())


@router.get("/rejected", response_model=Page[RejectedRow])
def list_rejected(
    employee_id: int | None = None,
    reason: str | None = None,
    date_from: datetime | None = None,
    date_to: datetime | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(require_roles(*ADMINS, HR)),
    db: Session = Depends(get_db),
) -> Page[RejectedRow]:
    """Refused punch attempts, newest first (FR-PNT-10)."""
    stmt = scope_filter(select(RejectedPunchAttempt), p, RejectedPunchAttempt)
    if employee_id is not None:
        stmt = stmt.where(RejectedPunchAttempt.employee_id == employee_id)
    if reason is not None:
        stmt = stmt.where(RejectedPunchAttempt.reason == reason)
    if date_from is not None:
        stmt = stmt.where(RejectedPunchAttempt.attempted_at >= date_from)
    if date_to is not None:
        stmt = stmt.where(RejectedPunchAttempt.attempted_at < date_to)
    stmt = stmt.order_by(RejectedPunchAttempt.attempted_at.desc(), RejectedPunchAttempt.id.desc())
    rows, total = paginate(db, stmt, pg)
    items = _named(db, rows, [RejectedRow.model_validate(r) for r in rows])
    return Page(items=items, total=total, **pg.model_dump())


def _named[R: PunchRow | RejectedRow](db: Session, rows: list[Any], items: list[R]) -> list[R]:
    """Adds the employee and site names that the Web tables show."""
    employees = {
        e.id: e
        for e in db.scalars(select(Employee).where(Employee.id.in_({r.employee_id for r in rows})))
    }
    sites = dict(
        db.execute(
            select(Site.id, Site.name).where(Site.id.in_({r.site_id for r in rows if r.site_id}))
        )
        .tuples()
        .all()
    )
    for item in items:
        emp = employees.get(item.employee_id)
        if emp is not None:
            item.employee_name, item.matricule = f"{emp.last_name} {emp.first_name}", emp.matricule
        item.site_name = sites.get(item.site_id) if item.site_id else None
    return items
