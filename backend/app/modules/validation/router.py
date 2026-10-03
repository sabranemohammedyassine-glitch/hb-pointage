"""Overtime validation endpoints (DE-API-08, FR-VAL-01…07)."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.db_errors import commit_or_conflict
from app.core.deps import STAFF, Principal, require_roles
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.scope import get_visible
from app.modules.anomalies import service as anomalies
from app.modules.anomalies.schemas import AttendanceDayDetailOut, OtValidationOut
from app.modules.attendance.models import AttendanceDay
from app.modules.attendance.views import day_out
from app.modules.reporting.filters import ReportFilters, filter_days, report_filters
from app.modules.rules.models import RuleSet
from app.modules.validation import schemas as s
from app.modules.validation import service

router = APIRouter(tags=["validation"])

staff = require_roles(*STAFF)


@router.get("/ot-validations/pending", response_model=Page[s.ValidationRow])
def pending_validations(
    level: int | None = Query(None, ge=1, le=2),
    f: ReportFilters = Depends(report_filters),
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(staff),
    db: Session = Depends(get_db),
) -> Page[s.ValidationRow]:
    """Days whose overtime waits for a decision: level 1 (Manager) or 2 (HR). The level
    defaults to the caller's."""
    wanted = level or service.level_of(p)
    levels = func.coalesce(RuleSet.validation_levels, 1)
    if wanted == 1:
        waiting = and_(AttendanceDay.validation_status == "PENDING", levels == 2)
    else:
        waiting = or_(
            AttendanceDay.validation_status.in_(("MANAGER_APPROVED", "MANAGER_REJECTED")),
            and_(AttendanceDay.validation_status == "PENDING", levels == 1),
        )
    stmt = (
        select(AttendanceDay)
        .outerjoin(RuleSet, RuleSet.id == AttendanceDay.rule_set_id)
        .where(waiting, AttendanceDay.status == "PENDING_VALIDATION", ~AttendanceDay.locked)
    )
    stmt = filter_days(stmt, f, p).order_by(AttendanceDay.work_date, AttendanceDay.employee_id)
    rows, total = paginate(db, stmt, pg)
    items = []
    for day in rows:
        rules = db.get(RuleSet, day.rule_set_id) if day.rule_set_id else None
        manager = service.last_decision(db, day, 1)
        items.append(
            s.ValidationRow(
                day=day_out(db, day),
                validation_levels=rules.validation_levels if rules else 1,
                manager_decision=OtValidationOut.model_validate(manager) if manager else None,
            )
        )
    return Page(items=items, total=total, **pg.model_dump())


@router.post(
    "/attendance-days/{day_id}/ot-validations",
    response_model=AttendanceDayDetailOut,
    status_code=201,
)
def decide(
    day_id: int,
    body: s.OtDecisionIn,
    p: Principal = Depends(staff),
    db: Session = Depends(get_db),
) -> AttendanceDayDetailOut:
    """Approves, adjusts or rejects the overtime of a day (FR-VAL-02/03); audited."""
    day = get_visible(db, p, AttendanceDay, day_id)
    service.decide(db, p, day, body)
    commit_or_conflict(db)
    return anomalies.detail(db, day)
