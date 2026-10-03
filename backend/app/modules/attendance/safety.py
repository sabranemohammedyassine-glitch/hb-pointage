"""Safety close job (DE-JOB-01, FR-EXT-05/06/08, SDD §9.5).

Every 15 minutes, each day that still has an open IN past its limit is closed by a
server-created OUT (source AUTO_SAFETY_CLOSE) flagged UNCLOSED and AUTO_EXIT_UNCERTAIN,
then recalculated, which sends it to review. With the `NONE` policy no OUT is created:
the recalculation alone flags the missing exit.

The OUT's client UUID is derived from the day, so a re-run never inserts it twice.
"""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.timeutil import utcnow
from app.engine.pairing import pair
from app.engine.safety import SafetyPolicy, close_limit, close_time, max_close_at
from app.modules.attendance.models import AttendanceDay
from app.modules.attendance.service import build_input, recompute_day
from app.modules.audit import service as audit
from app.modules.org.models import Employee
from app.modules.punch.models import Punch
from app.modules.punch.service import policy_for

log = logging.getLogger(__name__)

SAFETY_LOCK_KEY = 0x5341_4643  # "SAFC": one safety-close run at a time
SAFETY_NAMESPACE = uuid.UUID("6f1c3a52-7d0e-4b8e-9a51-2f4d7c1e9b30")
LOOKBACK_DAYS = 3
FLAGS = "UNCLOSED,AUTO_EXIT_UNCERTAIN"


def safety_uuid(day_id: int) -> uuid.UUID:
    return uuid.uuid5(SAFETY_NAMESPACE, f"safety:{day_id}")


def _last_inside(punches: list[Punch], since: datetime) -> datetime | None:
    """Latest punch of the day located inside its site zone, from the open IN onwards."""
    inside = [
        p.event_time
        for p in punches
        if p.event_time >= since
        and p.lat is not None
        and not (p.anomaly_code and "OUT_OF_ZONE" in p.anomaly_code)
    ]
    return max(inside, default=None)


def close_day(db: Session, day: AttendanceDay, now: datetime) -> bool:
    """Closes one day if it is still open past its limit. Returns True when it acted."""
    employee = db.get(Employee, day.employee_id)
    assert employee is not None
    inp, punches, _ = build_input(db, employee, day.work_date, now)
    open_in = pair(inp.punches, inp.rules.duplicate_window_sec).open_in
    if open_in is None:
        return False
    limit = close_limit(open_in.at, max_close_at(inp.resolved), inp.rules.max_shift_minutes)
    if now < limit:
        return False
    policy: SafetyPolicy = policy_for(db, employee.company_id, open_in.at).safety_close_policy  # type: ignore[assignment]
    at = close_time(
        policy,
        open_in.at,
        limit,
        inp.resolved.expected_out if inp.resolved and inp.resolved.working else None,
        _last_inside(punches, open_in.at),
    )
    if at is None:  # NONE: the recalculation flags MISSING_OUT
        if day.status != "PRESENT":
            return False
        recompute_day(db, employee.id, day.work_date, now)
        return True
    punch = Punch(
        client_uuid=safety_uuid(day.id),
        employee_id=employee.id,
        site_id=day.site_id,
        punch_type="OUT",
        source="AUTO_SAFETY_CLOSE",
        server_received_at=now,
        event_time=at,
        status="ACCEPTED_WITH_ANOMALY",
        anomaly_code=FLAGS,
        comment=f"Safety close ({policy})",
    )
    db.add(punch)
    db.flush()
    audit.record(
        db,
        None,
        "punch",
        punch.id,
        "SAFETY_CLOSE",
        new={
            "work_date": day.work_date.isoformat(),
            "event_time": at.isoformat(),
            "policy": policy,
        },
        company_id=employee.company_id,
    )
    recompute_day(db, employee.id, day.work_date, now)
    return True


def run_safety_close(db: Session, now: datetime | None = None) -> int:
    """Closes every overdue open day; returns how many days were closed. Commits."""
    if not db.scalar(text("SELECT pg_try_advisory_xact_lock(:k)"), {"k": SAFETY_LOCK_KEY}):
        return 0
    now = now or utcnow()
    days = list(
        db.scalars(
            select(AttendanceDay)
            .where(
                AttendanceDay.actual_in.is_not(None),
                AttendanceDay.actual_out.is_(None),
                AttendanceDay.locked.is_(False),
                AttendanceDay.work_date >= (now - timedelta(days=LOOKBACK_DAYS)).date(),
            )
            .order_by(AttendanceDay.work_date, AttendanceDay.id)
        )
    )
    closed = 0
    for day in days:
        if db.scalar(select(Punch.id).where(Punch.client_uuid == safety_uuid(day.id))):
            continue
        closed += close_day(db, day, now)
    db.commit()
    if closed:
        log.info("safety close: %d days closed", closed)
    return closed
