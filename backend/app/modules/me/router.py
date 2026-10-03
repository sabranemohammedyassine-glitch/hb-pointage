"""Mobile façade (DE-API-11): what the Android app shows and caches (FR-MOB-02…06)."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import Principal, require_employee
from app.core.errors import ApiError
from app.core.timeutil import local_date, utcnow
from app.engine.resolver import resolve
from app.engine.types import ResolvedDay
from app.modules.attendance import loader
from app.modules.attendance.models import Anomaly, AttendanceDay
from app.modules.audit import service as audit
from app.modules.auth.models import Device
from app.modules.me.schemas import (
    ConsentOut,
    ContextCacheOut,
    ContextDay,
    HistoryPunch,
    LastPunch,
    MobileSettings,
    MobileStatus,
    OpenDay,
    PlannedDay,
    TodayOut,
    TodaySite,
)
from app.modules.org.models import Company, Employee, Site
from app.modules.punch import repository as punch_repo
from app.modules.punch.service import PunchPolicy, policy_for

router = APIRouter(prefix="/me", tags=["mobile"])

MAX_SCHEDULE_DAYS = 31
# Fallback when a punch's day could not be recalculated yet: an IN in the last 24 h.
STATUS_WINDOW = timedelta(hours=24)

# SDD §8.1 mobile projection of the day status.
_MOBILE_STATUS: dict[str, MobileStatus] = {
    "PRESENT": "PRESENT",
    "CLOSED": "EXITED",
    "VALID": "EXITED",
    "PENDING_VALIDATION": "EXITED",
    "LOCKED": "EXITED",
    "TO_REVIEW": "ANOMALY",
}


def _employee(db: Session, p: Principal) -> tuple[Employee, str]:
    assert p.employee_id is not None
    employee = db.get(Employee, p.employee_id)
    company = db.get(Company, p.company_id)
    assert employee is not None
    return employee, company.timezone if company else "Africa/Casablanca"


def _sites(db: Session, employee_id: int, day: date) -> list[TodaySite]:
    return [
        TodaySite(
            id=s.id,
            name=s.name,
            city=s.city,
            lat=s.lat,
            lng=s.lng,
            radius_m=s.radius_m,
            assignment_kind=kind,
        )
        for s, kind in punch_repo.assigned_sites(db, employee_id, day)
    ]


def _planned(day: date, rd: ResolvedDay | None) -> PlannedDay:
    if rd is None:
        return PlannedDay(date=day, kind="NONE")
    spec = rd.spec
    working = rd.kind == "WORKING"
    return PlannedDay(
        date=day,
        kind=rd.kind,
        expected_in=rd.expected_in if working else None,
        expected_out=rd.expected_out if working else None,
        break_minutes=spec.break_minutes if spec and working and spec.break_mode != "NONE" else 0,
        label=rd.label,
    )


def _plan(db: Session, employee: Employee, date_from: date, date_to: date) -> list[PlannedDay]:
    ctx = loader.context_for(db, employee, date_from, date_to)
    days = [date_from + timedelta(days=i) for i in range((date_to - date_from).days + 1)]
    return [_planned(d, resolve(d, ctx)) for d in days]


def _settings(policy: PunchPolicy) -> MobileSettings:
    return MobileSettings(
        gps_policy=policy.gps_policy,
        gps_max_accuracy_m=policy.gps_max_accuracy_m,
        out_of_zone_policy=policy.out_of_zone_policy,
        auto_exit_enabled=policy.auto_exit_enabled,
        auto_exit_grace_min=policy.auto_exit_grace_min,
        auto_exit_confirmations=policy.auto_exit_confirmations,
    )


def _current_day(db: Session, employee_id: int, today: date) -> AttendanceDay | None:
    """The open day (possibly yesterday's night shift), else today's day."""
    rows = list(
        db.scalars(
            select(AttendanceDay).where(
                AttendanceDay.employee_id == employee_id,
                AttendanceDay.work_date.between(today - timedelta(days=1), today),
            )
        )
    )
    open_day = next((d for d in rows if d.status == "PRESENT"), None)
    return open_day or next((d for d in rows if d.work_date == today), None)


def _open_anomalies(db: Session, day_id: int) -> list[str]:
    return list(
        db.scalars(
            select(Anomaly.code)
            .where(Anomaly.attendance_day_id == day_id, Anomaly.status == "OPEN")
            .order_by(Anomaly.id)
        )
    )


@router.get("/today", response_model=TodayOut)
def today(p: Principal = Depends(require_employee), db: Session = Depends(get_db)) -> TodayOut:
    """Today's sites (with geofences), schedule and current status (FR-MOB-02/03)."""
    employee, tz = _employee(db, p)
    now = utcnow()
    day = local_date(now, tz)
    last = punch_repo.last_punch_since(db, employee.id, now - STATUS_WINDOW)
    current = _current_day(db, employee.id, day)
    status: MobileStatus = "NOT_PUNCHED"
    open_day = None
    if current is not None:
        status = _MOBILE_STATUS.get(current.status, "NOT_PUNCHED")
        open_day = OpenDay(
            work_date=current.work_date,
            status=current.status,
            actual_in=current.actual_in,
            anomalies=_open_anomalies(db, current.id),
        )
    elif last is not None and last.punch_type == "IN":
        status = "PRESENT"
    device = db.get(Device, p.device_id) if p.device_id else None
    return TodayOut(
        employee_id=employee.id,
        full_name=p.full_name,
        date=day,
        timezone=tz,
        sites=_sites(db, employee.id, day),
        status=status,
        last_punch=LastPunch(
            type=last.punch_type,
            source=last.source,
            event_time=last.event_time,
            site_id=last.site_id,
            status=last.status,
        )
        if last
        else None,
        schedule=_plan(db, employee, day, day)[0],
        day=open_day,
        settings=_settings(policy_for(db, employee.company_id, now)),
        consent_at=device.consent_at if device else None,
    )


@router.get("/schedule", response_model=list[PlannedDay])
def schedule(
    date_from: date = Query(alias="from"),
    date_to: date = Query(alias="to"),
    p: Principal = Depends(require_employee),
    db: Session = Depends(get_db),
) -> list[PlannedDay]:
    """The employee's resolved schedule, at most 31 days (FR-MOB-06)."""
    if date_to < date_from or (date_to - date_from).days >= MAX_SCHEDULE_DAYS:
        raise ApiError(400, "INVALID_RANGE", f"from..to must span 1 to {MAX_SCHEDULE_DAYS} days")
    employee, _ = _employee(db, p)
    return _plan(db, employee, date_from, date_to)


@router.get("/punches", response_model=list[HistoryPunch])
def punches(
    days: int = Query(7, ge=1, le=31),
    p: Principal = Depends(require_employee),
    db: Session = Depends(get_db),
) -> list[HistoryPunch]:
    """Recent punches with source and status, newest first (FR-MOB-05)."""
    employee, _ = _employee(db, p)
    rows = punch_repo.recent(db, employee.id, utcnow() - timedelta(days=days))
    names = {
        s.id: s.name for s in db.scalars(select(Site).where(Site.id.in_({r.site_id for r in rows})))
    }
    return [
        HistoryPunch(
            id=r.id,
            client_uuid=str(r.client_uuid),
            type=r.punch_type,
            source=r.source,
            status=r.status,
            event_time=r.event_time,
            site_id=r.site_id,
            site_name=names.get(r.site_id) if r.site_id else None,
            anomalies=r.anomaly_code.split(",") if r.anomaly_code else [],
            offline=r.offline,
        )
        for r in rows
    ]


@router.get("/context-cache", response_model=ContextCacheOut)
def context_cache(
    days: int = Query(7, ge=1, le=14),
    p: Principal = Depends(require_employee),
    db: Session = Depends(get_db),
) -> ContextCacheOut:
    """Geofences and schedules of the coming days, for the offline pre-check (FR-SYN-06)."""
    employee, tz = _employee(db, p)
    now = utcnow()
    start = local_date(now, tz)
    plan = _plan(db, employee, start, start + timedelta(days=days - 1))
    return ContextCacheOut(
        generated_at=now,
        timezone=tz,
        settings=_settings(policy_for(db, employee.company_id, now)),
        days=[ContextDay(schedule=d, sites=_sites(db, employee.id, d.date)) for d in plan],
    )


@router.post("/consent", response_model=ConsentOut)
def consent(p: Principal = Depends(require_employee), db: Session = Depends(get_db)) -> ConsentOut:
    """Records that the employee accepted the privacy notice on this phone (NFR-LEG-03)."""
    device = db.get(Device, p.device_id) if p.device_id else None
    if device is None:
        raise ApiError(400, "NO_DEVICE", "Mobile session without a device")
    if device.consent_at is None:
        device.consent_at = utcnow()
        audit.record(
            db,
            p,
            "device",
            device.id,
            "CONSENT",
            new={"consent_at": device.consent_at.isoformat()},
            company_id=p.company_id,
        )
        db.commit()
    return ConsentOut(consent_at=device.consent_at)
