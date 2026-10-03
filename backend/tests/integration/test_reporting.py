"""Dashboard, totals, history and daily jobs: FR-DSH-01…06, DE-JOB-03/04."""

import uuid
from datetime import date, datetime, timedelta
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.timeutil import today_local, utcnow
from app.modules.attendance import daily, service
from app.modules.attendance.models import AttendanceDay, RecalcQueue
from app.modules.punch.models import Punch
from tests.conftest import AuthFor
from tests.integration.test_attendance import API, add_punch, at

EVERY_DAY = [
    {"weekday": d, "start_time": "08:30", "end_time": "16:30", "break_minutes": 30}
    for d in range(1, 8)
]


def setup(client: TestClient, auth: AuthFor, emps: list[Any], **rules: Any) -> None:
    assert client.post(f"{API}/rule-sets", headers=auth("admin"), json=rules).status_code == 201
    sch = client.post(
        f"{API}/schedules",
        headers=auth("admin"),
        json={"name": "Tous les jours", "schedule_type": "FIXED", "days": EVERY_DAY},
    ).json()
    for emp in emps:
        r = client.post(
            f"{API}/schedule-assignments",
            headers=auth("admin"),
            json={
                "schedule_id": sch["id"],
                "target_type": "EMPLOYEE",
                "target_id": emp.id,
                "valid_from": "2026-01-01",
            },
        )
        assert r.status_code == 201, r.text


def test_dashboard_today(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    rabat, meknes = world["emp_rabat"], world["emp_meknes"]
    setup(client, auth, [rabat, meknes])
    today = today_local()
    add_punch(db, rabat, "IN", at(today, 8, 40), world["rabat"].id)
    service.recompute_day(db, rabat.id, today)
    service.recompute_day(db, meknes.id, today)
    yesterday = today - timedelta(days=1)
    add_punch(db, meknes, "IN", at(yesterday, 8, 30), world["meknes"].id)
    service.recompute_day(db, meknes.id, yesterday)  # MISSING_OUT: an anomaly day
    db.commit()

    r = client.get(f"{API}/dashboard/today", headers=auth("hr"))
    assert r.status_code == 200, r.text
    body = r.json()
    c = body["counts"]
    assert body["date"] == today.isoformat()
    assert (c["expected"], c["present"], c["late"]) == (2, 1, 1)
    assert c["absent"] + c["not_arrived"] <= 1 and c["exited"] == 0
    assert yesterday.isoformat() in [row["day"]["work_date"] for row in body["anomaly_days"]]

    # Filters and scope: the Meknès manager sees only Meknès.
    mine = client.get(f"{API}/dashboard/today", headers=auth("manager")).json()["counts"]
    assert (mine["expected"], mine["present"]) == (1, 0)
    by_site = client.get(
        f"{API}/dashboard/today", headers=auth("hr"), params={"site_id": world["rabat"].id}
    ).json()["counts"]
    assert by_site["expected"] == 1 and by_site["present"] == 1


def test_dashboard_totals_and_history(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup(client, auth, [emp], ot_validation="AUTOMATIC")
    for day in (date(2026, 5, 11), date(2026, 5, 12)):
        add_punch(db, emp, "IN", at(day, 8, 30), world["rabat"].id)
        add_punch(db, emp, "OUT", at(day, 17, 30), world["rabat"].id)
        service.recompute_day(db, emp.id, day)
    db.commit()
    params = {"date_from": "2026-05-01", "date_to": "2026-05-31"}
    r = client.get(f"{API}/dashboard/totals", headers=auth("hr"), params=params)
    assert r.status_code == 200, r.text
    body = r.json()
    t = body["totals"]
    assert (t["days"], t["worked_days"], t["employees"]) == (2, 2, 1)
    assert (t["normal_min"], t["ot_candidate_min"], t["ot_retained_min"]) == (900, 120, 120)
    assert t["ot_retained_by_category"] == {"WORKDAY_DAY": 120}
    assert [s["date"] for s in body["series"]] == ["2026-05-11", "2026-05-12"]
    assert {c["code"] for c in body["categories"]} >= {"WORKDAY_DAY", "HOLIDAY_NIGHT"}
    missing = client.get(f"{API}/dashboard/totals", headers=auth("hr"))
    assert missing.status_code == 422

    r = client.get(f"{API}/employees/{emp.id}/history", headers=auth("hr"), params=params)
    assert r.status_code == 200, r.text
    h = r.json()
    assert [d["work_date"] for d in h["days"]] == ["2026-05-12", "2026-05-11"]
    assert h["weeks"][0]["key"] == "2026-W20" and h["months"][0]["net_min"] == 1020
    assert h["totals"]["ot_retained_min"] == 120 and h["matricule"] == "EMP-R"
    denied = client.get(f"{API}/employees/{emp.id}/history", headers=auth("manager"), params=params)
    assert denied.status_code == 403


def test_pending_overtime_is_not_retained(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup(client, auth, [emp])  # REQUIRES_VALIDATION
    day = date(2026, 5, 12)
    add_punch(db, emp, "IN", at(day, 8, 30), world["rabat"].id)
    add_punch(db, emp, "OUT", at(day, 17, 30), world["rabat"].id)
    service.recompute_day(db, emp.id, day)
    db.commit()
    t = client.get(
        f"{API}/dashboard/totals",
        headers=auth("hr"),
        params={"date_from": "2026-05-12", "date_to": "2026-05-12"},
    ).json()["totals"]
    assert (t["ot_candidate_min"], t["ot_retained_min"], t["ot_pending_min"]) == (60, 0, 60)


def test_punch_listing_carries_names(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    add_punch(db, world["emp_rabat"], "IN", at(date(2026, 5, 12), 8, 30), world["rabat"].id)
    db.commit()
    (row,) = client.get(f"{API}/punches", headers=auth("hr")).json()["items"]
    assert row["matricule"] == "EMP-R" and row["site_name"] == "Rabat"
    assert row["employee_name"].startswith("E")


def test_daily_jobs_create_and_expire_days(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup(client, auth, [emp])
    db.query(RecalcQueue).delete()
    db.commit()
    queued = daily.enqueue_daily(db)
    assert queued >= 4  # company A's employees, yesterday and today (and company B's)
    pairs = set(db.execute(select(RecalcQueue.employee_id, RecalcQueue.work_date)).tuples())
    today = today_local()
    assert {(emp.id, today), (emp.id, today - timedelta(days=1))} <= pairs

    # A SCHEDULED day whose planned end has passed is queued, then becomes ABSENT.
    db.query(RecalcQueue).delete()
    day = date(2026, 5, 12)
    computed = service.recompute_day(db, emp.id, day, as_of=at(day, 7, 0))
    assert computed.day is not None and computed.day.status == "SCHEDULED"
    db.commit()
    assert daily.expire_scheduled(db) == 1
    while service.drain(db):
        pass
    assert (
        db.scalar(
            select(AttendanceDay.status).where(
                AttendanceDay.employee_id == emp.id, AttendanceDay.work_date == day
            )
        )
        == "ABSENT"
    )


def test_retention_anonymises_old_positions(db: Session, world: dict[str, Any]) -> None:
    old = utcnow() - timedelta(days=400)
    recent = utcnow() - timedelta(days=10)
    rows = []
    for when in (old, recent):
        p = Punch(
            client_uuid=uuid.uuid4(),
            employee_id=world["emp_rabat"].id,
            site_id=world["rabat"].id,
            punch_type="IN",
            source="MANUAL",
            server_received_at=when,
            event_time=when,
            status="ACCEPTED",
            lat=34.02,
            lng=-6.84,
            accuracy_m=12.0,
        )
        db.add(p)
        rows.append(p)
    db.commit()
    assert daily.anonymise_positions(db) >= 1
    for p in rows:
        db.refresh(p)
    assert (rows[0].lat, rows[0].lng, rows[0].accuracy_m) == (None, None, None)
    assert rows[1].lat == 34.02
    assert isinstance(rows[0].event_time, datetime)  # the punch itself is kept
