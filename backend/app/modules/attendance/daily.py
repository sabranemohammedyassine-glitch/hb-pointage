"""Daily attendance jobs (DE-JOB-03, DE-JOB-04).

- `enqueue_daily` (02:00 local, and at worker start): queues yesterday and today for every
  active employee, so scheduled days exist before anyone punches and the dashboard can
  count absences (FR-DSH-01). The recalculation queue then creates them.
- `expire_scheduled` (every 15 min): queues the SCHEDULED days whose planned end has
  passed; the recalculation turns them ABSENT.
- `anonymise_positions` (weekly): clears the positions of punches and refused attempts
  older than the retention period (NFR-LEG-04), through a narrow database function since
  punches are insert-only for the API role.
"""

from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.timeutil import local_date, utcnow
from app.modules.attendance import planner
from app.modules.attendance.models import AttendanceDay, RecalcQueue
from app.modules.audit import service as audit
from app.modules.org.models import Company


def enqueue_daily(db: Session, now: datetime | None = None) -> int:
    now = now or utcnow()
    queued = 0
    for company in db.scalars(select(Company).where(Company.active)):
        today = local_date(now, company.timezone)
        queued += planner.enqueue(
            db,
            planner.employees_of_company(company.id),
            today - timedelta(days=1),
            today,
            "daily",
        )
    db.commit()
    return queued


def expire_scheduled(db: Session, now: datetime | None = None) -> int:
    now = now or utcnow()
    due = select(AttendanceDay.employee_id, AttendanceDay.work_date, text("'expected end passed'"))
    due = due.where(
        AttendanceDay.status == "SCHEDULED",
        AttendanceDay.expected_out < now,
        AttendanceDay.locked.is_(False),
    )
    stmt = (
        insert(RecalcQueue)
        .from_select(["employee_id", "work_date", "reason"], due)
        .on_conflict_do_nothing(constraint="uq_recalc_queue_employee_date")
        .returning(RecalcQueue.id)
    )
    queued = len(db.execute(stmt).all())
    db.commit()
    return queued


def anonymise_positions(db: Session, now: datetime | None = None) -> int:
    months = get_settings().position_retention_months
    before = (now or utcnow()) - timedelta(days=round(months * 30.44))
    cleared = int(db.scalar(text("SELECT anonymise_positions(:b)"), {"b": before}) or 0)
    if cleared:
        audit.record(
            db,
            None,
            "punch",
            None,
            "ANONYMISE_POSITIONS",
            new={"before": before.isoformat(), "rows": cleared},
        )
    db.commit()
    return cleared
