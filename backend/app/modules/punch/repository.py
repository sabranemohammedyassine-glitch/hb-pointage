from datetime import date, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.org.models import Assignment, Site
from app.modules.org.repository import valid_on
from app.modules.punch.models import Punch


def by_client_uuid(db: Session, client_uuid: UUID) -> Punch | None:
    return db.scalar(select(Punch).where(Punch.client_uuid == client_uuid))


def assigned_sites(db: Session, employee_id: int, day: date) -> list[tuple[Site, str]]:
    """Active sites of the assignments valid on `day` (FR-PNT-05), with the assignment kind."""
    rows = db.execute(
        select(Site, Assignment.kind)
        .join(Assignment, Assignment.site_id == Site.id)
        .where(
            Assignment.employee_id == employee_id, valid_on(Assignment, day), Site.active.is_(True)
        )
        .order_by(Assignment.kind, Site.name)  # PRINCIPAL before TEMPORARY
    )
    return [(site, kind) for site, kind in rows.tuples()]


def last_punch_since(db: Session, employee_id: int, since: datetime) -> Punch | None:
    return db.scalar(
        select(Punch)
        .where(Punch.employee_id == employee_id, Punch.event_time >= since)
        .order_by(Punch.event_time.desc(), Punch.id.desc())
        .limit(1)
    )


def last_punch_at_or_before(db: Session, employee_id: int, at: datetime) -> Punch | None:
    return db.scalar(
        select(Punch)
        .where(Punch.employee_id == employee_id, Punch.event_time <= at)
        .order_by(Punch.event_time.desc(), Punch.id.desc())
        .limit(1)
    )


def recent(db: Session, employee_id: int, since: datetime) -> list[Punch]:
    return list(
        db.scalars(
            select(Punch)
            .where(Punch.employee_id == employee_id, Punch.event_time >= since)
            .order_by(Punch.event_time.desc(), Punch.id.desc())
        )
    )
