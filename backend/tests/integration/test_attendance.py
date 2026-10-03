"""Attendance service and API: FR-CAL-01/07/08/09, T13 end to end, recalculation queue."""

import uuid
from datetime import date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutil import today_local
from app.modules.attendance import service
from app.modules.attendance.models import Anomaly, AttendanceDay, RecalcQueue
from app.modules.org.models import Employee
from app.modules.punch.models import Punch
from tests.conftest import AuthFor, Factory
from tests.integration.test_punch import punch_body

API = "/api/v1"
Z = ZoneInfo("Africa/Casablanca")
SIEGE = [
    {"weekday": d, "start_time": "08:30", "end_time": "16:30", "break_minutes": 30}
    for d in range(1, 6)
]


def last_weekday(weekday: int, before: date | None = None) -> date:
    """Most recent ISO `weekday` strictly before `before` (default: today)."""
    day = (before or today_local()) - timedelta(days=1)
    while day.isoweekday() != weekday:
        day -= timedelta(days=1)
    return day


def at(day: date, hh: int, mm: int) -> datetime:
    return datetime(day.year, day.month, day.day, hh, mm, tzinfo=Z)


def add_punch(db: Session, emp: Employee, kind: str, when: datetime, site_id: int) -> Punch:
    p = Punch(
        client_uuid=uuid.uuid4(),
        employee_id=emp.id,
        site_id=site_id,
        punch_type=kind,
        source="MANUAL",
        server_received_at=when,
        event_time=when,
        status="ACCEPTED",
    )
    db.add(p)
    db.flush()
    return p


def setup_siege(client: TestClient, auth: AuthFor, emp: Employee) -> dict[str, Any]:
    assert client.post(f"{API}/rule-sets", headers=auth("admin"), json={}).status_code == 201
    r = client.post(
        f"{API}/schedules",
        headers=auth("admin"),
        json={"name": "Siège", "schedule_type": "FIXED", "days": SIEGE},
    )
    sch = r.json()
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
    return sch


def get_day(client: TestClient, auth: AuthFor, emp: Employee, day: date) -> dict[str, Any]:
    r = client.get(
        f"{API}/attendance-days",
        params={"employee_id": emp.id, "date_from": day.isoformat(), "date_to": day.isoformat()},
        headers=auth("hr"),
    )
    items = r.json()["items"]
    assert len(items) == 1, items
    return items[0]


def test_t13_end_to_end(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    day = date(2026, 5, 12)
    add_punch(db, emp, "IN", at(day, 8, 42), world["rabat"].id)
    add_punch(db, emp, "OUT", at(day, 17, 48), world["rabat"].id)
    service.recompute_day(db, emp.id, day)
    db.commit()

    d = get_day(client, auth, emp, day)
    assert (d["late_min"], d["gross_min"], d["break_min"], d["net_min"]) == (12, 546, 30, 516)
    assert (d["target_min"], d["normal_min"], d["surplus_net_min"]) == (450, 450, 66)
    assert (d["after_end_min"], d["ot_candidate_min"]) == (78, 66)
    assert d["ot_by_category"] == {"WORKDAY_DAY": 66}
    assert d["status"] == "PENDING_VALIDATION" and d["validation_status"] == "PENDING"
    assert d["rule_set_version"] == 1 and d["schedule_version"] == 1
    assert d["site_id"] == world["rabat"].id and d["matricule"] == "EMP-R"


def test_unchanged_inputs_are_skipped(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    day = date(2026, 5, 12)
    add_punch(db, emp, "IN", at(day, 8, 30), world["rabat"].id)
    add_punch(db, emp, "OUT", at(day, 16, 30), world["rabat"].id)
    first = service.recompute_day(db, emp.id, day)
    second = service.recompute_day(db, emp.id, day)
    assert not first.skipped and second.skipped
    assert first.day is not None and first.day.status == "VALID"


def test_decided_validation_survives_same_candidate(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    day = date(2026, 5, 12)
    add_punch(db, emp, "IN", at(day, 8, 30), world["rabat"].id)
    out = add_punch(db, emp, "OUT", at(day, 17, 30), world["rabat"].id)
    computed = service.recompute_day(db, emp.id, day)
    assert computed.day is not None
    computed.day.validation_status, computed.day.ot_retained_min = "APPROVED", 60
    computed.day.input_hash = "stale"
    again = service.recompute_day(db, emp.id, day)
    assert again.day is not None and again.day.validation_status == "APPROVED"
    # A later OUT changes the candidate: the workflow restarts (SDD §8.3).
    db.delete(out)  # test-only: the owner role may delete punches
    add_punch(db, emp, "OUT", at(day, 18, 0), world["rabat"].id)
    restarted = service.recompute_day(db, emp.id, day)
    assert restarted.day is not None and restarted.day.validation_status == "PENDING"
    assert restarted.day.ot_retained_min is None


def test_absent_day_raises_blocking_anomaly_then_clears(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    day = date(2026, 5, 12)
    computed = service.recompute_day(db, emp.id, day)
    assert computed.day is not None and computed.day.status == "ABSENT"
    anomalies = list(
        db.scalars(select(Anomaly).where(Anomaly.attendance_day_id == computed.day.id))
    )
    assert [(a.code, a.severity, a.status) for a in anomalies] == [("ABSENT", "BLOCKING", "OPEN")]

    add_punch(db, emp, "IN", at(day, 8, 30), world["rabat"].id)
    add_punch(db, emp, "OUT", at(day, 16, 30), world["rabat"].id)
    service.recompute_day(db, emp.id, day)
    db.refresh(anomalies[0])
    assert anomalies[0].status == "AUTO_CLEARED"
    assert get_day(client, auth, emp, day)["anomalies"] == []


def test_night_shift_day_is_the_start_date(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_meknes"]
    client.post(f"{API}/rule-sets", headers=auth("admin"), json={})
    sch = client.post(
        f"{API}/schedules",
        headers=auth("admin"),
        json={
            "name": "Nuit",
            "schedule_type": "SHIFT",
            "rotation_slots": 1,
            "rotation_slot_days": 1,
            "days": [{"rotation_index": 0, "start_time": "22:00", "end_time": "06:00"}],
        },
    ).json()
    client.post(
        f"{API}/schedule-assignments",
        headers=auth("admin"),
        json={
            "schedule_id": sch["id"],
            "target_type": "SITE",
            "target_id": world["meknes"].id,
            "valid_from": "2026-01-01",
        },
    )
    day = date(2026, 5, 12)
    add_punch(db, emp, "IN", at(day, 21, 57), world["meknes"].id)
    add_punch(db, emp, "OUT", at(day + timedelta(days=1), 6, 3), world["meknes"].id)
    done = service.recompute_now(db, emp.id, [day, day + timedelta(days=1)])
    assert len(done[day].punch_ids) == 2 and done[day + timedelta(days=1)].punch_ids == ()
    stored = done[day].day
    assert stored is not None and (stored.gross_min, stored.status) == (486, "PENDING_VALIDATION")


def test_schedule_change_is_recalculated_by_the_queue(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    sch = setup_siege(client, auth, emp)
    day = last_weekday(2)
    add_punch(db, emp, "IN", at(day, 8, 30), world["rabat"].id)
    add_punch(db, emp, "OUT", at(day, 16, 30), world["rabat"].id)
    assert service.drain(db) > 0  # the assignment queued the recent days
    assert get_day(client, auth, emp, day)["net_min"] == 450

    longer_break = [dict(d, break_minutes=60) for d in SIEGE]
    client.put(f"{API}/schedules/{sch['id']}/days", headers=auth("admin"), json=longer_break)
    service.drain(db)
    d = get_day(client, auth, emp, day)
    assert (d["net_min"], d["target_min"], d["schedule_version"]) == (420, 420, 2)
    assert db.scalar(select(func.count()).select_from(RecalcQueue)) == 0


def test_punch_returns_its_attendance_day(
    client: TestClient, f: Factory, world: dict[str, Any]
) -> None:
    mobile = f.mobile_login(world["emp_rabat"])
    r = client.post(f"{API}/punches", headers=mobile["headers"], json=punch_body())
    assert r.status_code == 201, r.text
    assert r.json()["day"]["status"] == "PRESENT"


def test_manager_sees_days_in_scope_only(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    day = date(2026, 5, 12)
    for emp, site in ((world["emp_rabat"], world["rabat"]), (world["emp_meknes"], world["meknes"])):
        add_punch(db, emp, "IN", at(day, 9, 0), site.id)
        add_punch(db, emp, "OUT", at(day, 17, 0), site.id)
        service.recompute_day(db, emp.id, day)
    db.commit()
    items = client.get(f"{API}/attendance-days", headers=auth("manager")).json()["items"]
    assert [i["employee_id"] for i in items] == [world["emp_meknes"].id]
    assert items[0]["anomalies"][0]["code"] == "NO_SCHEDULE"
    rabat_day = db.scalar(
        select(AttendanceDay).where(AttendanceDay.employee_id == world["emp_rabat"].id)
    )
    assert rabat_day is not None
    r = client.get(f"{API}/attendance-days/{rabat_day.id}", headers=auth("manager"))
    assert r.status_code == 403
    r = client.get(f"{API}/attendance-days/{rabat_day.id}", headers=auth("admin_b"))
    assert r.status_code == 404


def test_recalculate_endpoint_queues_the_period(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    body = {"date_from": "2026-05-01", "date_to": "2026-05-31"}
    r = client.post(f"{API}/attendance/recalculate", headers=auth("hr"), json=body)
    assert r.status_code == 202 and r.json()["queued"] == 2 * 31  # two employees in company A
    again = client.post(f"{API}/attendance/recalculate", headers=auth("hr"), json=body)
    assert again.json()["queued"] == 0  # already queued
    r = client.post(f"{API}/attendance/recalculate", headers=auth("manager"), json=body)
    assert r.status_code == 403


def test_totals_by_week_and_month(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    monday = date(2026, 5, 11)
    for i in range(5):
        day = monday + timedelta(days=i)
        add_punch(db, emp, "IN", at(day, 8, 30), world["rabat"].id)
        add_punch(db, emp, "OUT", at(day, 17, 30), world["rabat"].id)
        service.recompute_day(db, emp.id, day)
    db.commit()
    r = client.get(
        f"{API}/attendance/totals",
        params={"employee_id": emp.id, "date_from": "2026-05-01", "date_to": "2026-05-31"},
        headers=auth("hr"),
    )
    week = r.json()["weeks"][0]
    assert week["key"] == "2026-W20" and week["net_min"] == 5 * 510
    assert week["ot_by_category"] == {"WORKDAY_DAY": 300} and week["over_base_min"] == 0
    assert r.json()["months"][0]["worked_days"] == 5


def test_resolve_preview(client: TestClient, auth: AuthFor, world: dict[str, Any]) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    client.post(
        f"{API}/holidays",
        headers=auth("admin"),
        json={"day": "2026-05-01", "label": "Fête du Travail"},
    )
    r = client.get(
        f"{API}/schedules/resolve",
        params={"employee_id": emp.id, "date_from": "2026-04-30", "date_to": "2026-05-03"},
        headers=auth("manager"),
    )
    # The manager is scoped to Meknès: Rabat employees are out of scope.
    assert r.status_code == 403
    r = client.get(
        f"{API}/schedules/resolve",
        params={"employee_id": emp.id, "date_from": "2026-04-30", "date_to": "2026-05-03"},
        headers=auth("hr"),
    )
    days = r.json()
    assert [d["kind"] for d in days] == ["WORKING", "HOLIDAY", "REST", "REST"]
    assert days[0]["source"] == "EMPLOYEE" and days[0]["target_minutes"] == 450
    assert days[0]["schedule_name"] == "Siège" and days[1]["label"] == "Fête du Travail"
