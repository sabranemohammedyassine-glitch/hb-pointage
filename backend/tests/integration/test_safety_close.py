"""Safety close job: T05, FR-EXT-05/06/08, DE-JOB-01."""

from datetime import timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance import service
from app.modules.attendance.models import Anomaly, AttendanceDay
from app.modules.attendance.safety import run_safety_close
from app.modules.punch.models import Punch
from tests.conftest import AuthFor
from tests.integration.test_attendance import SIEGE, add_punch, at, last_weekday

API = "/api/v1"


def open_day(
    client: TestClient, auth: AuthFor, db: Session, world: dict[str, Any], **rules: Any
) -> tuple[Any, Any]:
    """An employee on the Siège schedule who punched in at 08:35 and never out."""
    emp = world["emp_rabat"]
    assert client.post(f"{API}/rule-sets", headers=auth("admin"), json=rules).status_code == 201
    sch = client.post(
        f"{API}/schedules",
        headers=auth("admin"),
        json={"name": "Siège", "schedule_type": "FIXED", "days": SIEGE},
    ).json()
    client.post(
        f"{API}/schedule-assignments",
        headers=auth("admin"),
        json={
            "schedule_id": sch["id"],
            "target_type": "EMPLOYEE",
            "target_id": emp.id,
            "valid_from": "2026-01-01",
        },
    )
    day = last_weekday(2)
    punch_in = add_punch(db, emp, "IN", at(day, 8, 35), world["rabat"].id)
    service.recompute_day(db, emp.id, day, at(day, 12, 0))
    stored = db.scalar(select(AttendanceDay).where(AttendanceDay.employee_id == emp.id))
    assert stored is not None and stored.status == "PRESENT"
    return stored, punch_in


def safety_punches(db: Session) -> list[Punch]:
    return list(db.scalars(select(Punch).where(Punch.source == "AUTO_SAFETY_CLOSE")))


def codes(db: Session, day: AttendanceDay) -> set[str]:
    rows = db.scalars(
        select(Anomaly.code).where(Anomaly.attendance_day_id == day.id, Anomaly.status == "OPEN")
    )
    return set(rows)


def test_t05_planned_end(
    client: TestClient, auth: AuthFor, db: Session, world: dict[str, Any]
) -> None:
    day, _ = open_day(client, auth, db, world)
    d = day.work_date
    assert run_safety_close(db, at(d, 23, 0)) == 0  # IN + 16 h not reached yet
    assert run_safety_close(db, at(d, 8, 35) + timedelta(hours=16, minutes=1)) == 1

    [punch] = safety_punches(db)
    assert punch.punch_type == "OUT" and punch.event_time == at(d, 16, 30)
    assert punch.anomaly_code == "UNCLOSED,AUTO_EXIT_UNCERTAIN"
    db.refresh(day)
    assert day.status == "TO_REVIEW" and day.actual_out == at(d, 16, 30)
    assert codes(db, day) == {"UNCLOSED", "AUTO_EXIT_UNCERTAIN"}

    assert run_safety_close(db, at(d, 8, 35) + timedelta(days=1)) == 0  # idempotent
    assert len(safety_punches(db)) == 1


def test_t05_last_known_inside(
    client: TestClient, auth: AuthFor, db: Session, world: dict[str, Any]
) -> None:
    day, punch_in = open_day(client, auth, db, world, safety_close_policy="LAST_KNOWN_INSIDE")
    punch_in.lat, punch_in.lng = 34.020882, -6.841650
    db.flush()
    run_safety_close(db, at(day.work_date, 8, 35) + timedelta(hours=17))
    [punch] = safety_punches(db)
    assert punch.event_time == at(day.work_date, 8, 35)


def test_t05_none_only_flags_the_day(
    client: TestClient, auth: AuthFor, db: Session, world: dict[str, Any]
) -> None:
    day, _ = open_day(client, auth, db, world, safety_close_policy="NONE")
    assert run_safety_close(db, at(day.work_date, 8, 35) + timedelta(hours=17)) == 1
    assert safety_punches(db) == []
    db.refresh(day)
    assert day.status == "TO_REVIEW" and codes(db, day) == {"MISSING_OUT"}
    assert run_safety_close(db, at(day.work_date, 8, 35) + timedelta(hours=18)) == 0


def test_locked_day_is_left_alone(
    client: TestClient, auth: AuthFor, db: Session, world: dict[str, Any]
) -> None:
    day, _ = open_day(client, auth, db, world)
    day.locked = True
    db.flush()
    assert run_safety_close(db, at(day.work_date, 8, 35) + timedelta(hours=17)) == 0
    assert safety_punches(db) == []
