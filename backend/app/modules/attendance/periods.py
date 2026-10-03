"""Payroll period lock (FR-CAL-11, SDD §8.1). A locked month is never recalculated: its
days become LOCKED and every change to them is refused until HR reopens it. Both lock and
unlock are audited; unlocking recalculates the month."""

from collections import Counter
from datetime import date, timedelta

from sqlalchemy import and_, delete, exists, func, select, update
from sqlalchemy.orm import Session

from app.core.deps import Principal
from app.core.errors import ApiError, conflict, not_found
from app.modules.attendance import planner
from app.modules.attendance.models import Anomaly, AttendanceDay, PeriodLock
from app.modules.audit import service as audit
from app.modules.org.models import Employee

NOT_READY_STATUSES = ("PRESENT", "TO_REVIEW", "PENDING_VALIDATION")


def parse_month(value: str) -> tuple[date, date]:
    try:
        year, month = (int(x) for x in value.split("-"))
        start = date(year, month, 1)
    except ValueError as exc:
        raise ApiError(422, "INVALID_MONTH", "Give the month as YYYY-MM") from exc
    end = (start + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return start, end


def _days(company_id: int, start: date, end: date):  # type: ignore[no-untyped-def]
    return and_(
        AttendanceDay.employee_id.in_(select(Employee.id).where(Employee.company_id == company_id)),
        AttendanceDay.work_date.between(start, end),
    )


def lock(
    db: Session, p: Principal, company_id: int, month: str, reason: str, force: bool
) -> PeriodLock:
    start, end = parse_month(month)
    if db.scalar(
        select(PeriodLock.id).where(PeriodLock.company_id == company_id, PeriodLock.month == start)
    ):
        raise conflict("PERIOD_ALREADY_LOCKED", "This month is already locked")
    in_month = _days(company_id, start, end)
    blocking = exists().where(
        Anomaly.attendance_day_id == AttendanceDay.id,
        Anomaly.status == "OPEN",
        Anomaly.severity == "BLOCKING",
    )
    not_ready = db.scalar(
        select(func.count())
        .select_from(AttendanceDay)
        .where(in_month, blocking | AttendanceDay.status.in_(NOT_READY_STATUSES))
    )
    if not_ready and not force:
        raise ApiError(
            409,
            "PERIOD_NOT_READY",
            "Days still need review or validation",
            f"{not_ready} day(s) have open blocking anomalies or pending overtime",
            extra={"days": not_ready},
        )
    statuses = Counter(
        db.scalars(select(AttendanceDay.status).where(in_month, ~AttendanceDay.locked))
    )
    row = PeriodLock(company_id=company_id, month=start, locked_by=p.id)
    db.add(row)
    db.flush()
    db.execute(update(AttendanceDay).where(in_month).values(locked=True, status="LOCKED"))
    locked = sum(statuses.values())
    audit.record(
        db,
        p,
        "period_lock",
        row.id,
        "LOCK",
        old={"statuses": dict(statuses)},
        new={"month": month, "days": locked, "forced": bool(not_ready)},
        reason=reason,
        company_id=company_id,
    )
    return row


def unlock(db: Session, p: Principal, company_id: int, month: str, reason: str) -> int:
    """Reopens a month and queues its days for recalculation; returns how many."""
    start, end = parse_month(month)
    row = db.scalar(
        select(PeriodLock).where(PeriodLock.company_id == company_id, PeriodLock.month == start)
    )
    if row is None:
        raise not_found("Period lock")
    in_month = _days(company_id, start, end)
    db.execute(update(AttendanceDay).where(in_month).values(locked=False))
    db.execute(delete(PeriodLock).where(PeriodLock.id == row.id))
    queued = planner.enqueue(
        db,
        planner.employees_of_company(company_id),
        start,
        end,
        "period unlocked",
        horizon=False,
    )
    audit.record(
        db,
        p,
        "period_lock",
        row.id,
        "UNLOCK",
        old={"month": month, "locked_by": row.locked_by},
        new={"queued": queued},
        reason=reason,
        company_id=company_id,
    )
    return queued
