"""Planning API: FR-PLN-01…07, DR-04, recalculation enqueueing (FR-CAL-07)."""

from datetime import timedelta
from typing import Any

from fastapi.routing import APIRoute
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.timeutil import today_local
from app.main import app
from app.modules.attendance.models import RecalcQueue
from tests.conftest import AuthFor

API = "/api/v1"

WORKWEEK = [
    {
        "weekday": d,
        "start_time": "08:30",
        "end_time": "16:30",
        "break_minutes": 30,
        "tol_late_min": 10,
    }
    for d in range(1, 6)
]


def _schedule(client: TestClient, auth: AuthFor, **body: Any) -> dict[str, Any]:
    payload = {"name": "Siège 08:30-16:30", "schedule_type": "FIXED", "days": WORKWEEK} | body
    r = client.post(f"{API}/schedules", headers=auth("admin"), json=payload)
    assert r.status_code == 201, r.text
    return r.json()


def _queued(db: Session, employee_id: int) -> int:
    stmt = select(func.count()).where(RecalcQueue.employee_id == employee_id)
    return db.scalar(stmt) or 0


# --- Schedules ------------------------------------------------------------------


def test_create_fixed_schedule_with_days(client: TestClient, auth: AuthFor) -> None:
    sch = _schedule(client, auth)
    assert sch["version"] == 1 and len(sch["days"]) == 5
    assert sch["days"][0]["start_time"] == "08:30:00" and sch["days"][0]["break_minutes"] == 30


def test_weekday_twice_rejected(client: TestClient, auth: AuthFor) -> None:
    r = client.post(
        f"{API}/schedules",
        headers=auth("admin"),
        json={"name": "x", "schedule_type": "FIXED", "days": [WORKWEEK[0], WORKWEEK[0]]},
    )
    assert r.status_code == 422


def test_variable_needs_window_and_target(client: TestClient, auth: AuthFor) -> None:
    day = {"weekday": 1, "start_time": "08:00", "end_time": "18:00"}
    body = {"name": "Flex", "schedule_type": "VARIABLE", "days": [day]}
    assert client.post(f"{API}/schedules", headers=auth("admin"), json=body).status_code == 422
    day |= {"arrival_window_end": "10:00", "target_minutes": 480}
    assert client.post(f"{API}/schedules", headers=auth("admin"), json=body).status_code == 201


def test_shift_needs_one_day_per_slot(client: TestClient, auth: AuthFor) -> None:
    slots = [
        {"rotation_index": 0, "start_time": "06:00", "end_time": "14:00"},
        {"rotation_index": 1, "start_time": "14:00", "end_time": "22:00"},
        {"rotation_index": 2, "start_time": "22:00", "end_time": "06:00"},
    ]
    body = {
        "name": "3x8",
        "schedule_type": "SHIFT",
        "rotation_slots": 3,
        "rotation_slot_days": 7,
        "days": slots[:2],
    }
    assert client.post(f"{API}/schedules", headers=auth("admin"), json=body).status_code == 422
    body["days"] = slots
    r = client.post(f"{API}/schedules", headers=auth("admin"), json=body)
    assert r.status_code == 201 and len(r.json()["days"]) == 3


def test_replace_days_bumps_version_and_enqueues(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    sch = _schedule(client, auth)
    emp = world["emp_rabat"]
    start = (today_local() - timedelta(days=3)).isoformat()
    r = client.post(
        f"{API}/schedule-assignments",
        headers=auth("admin"),
        json={
            "schedule_id": sch["id"],
            "target_type": "EMPLOYEE",
            "target_id": emp.id,
            "valid_from": start,
        },
    )
    assert r.status_code == 201, r.text
    assert _queued(db, emp.id) == 4  # the 3 past days and today

    db.execute(RecalcQueue.__table__.delete())
    r = client.put(f"{API}/schedules/{sch['id']}/days", headers=auth("admin"), json=WORKWEEK[:3])
    assert r.status_code == 200 and r.json()["version"] == 2 and len(r.json()["days"]) == 3
    assert _queued(db, emp.id) == 4


def test_site_default_schedule_enqueues_site_employees(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    sch = _schedule(client, auth, schedule_type="SITE_DEFAULT")
    world["rabat"].default_schedule_id = sch["id"]
    db.flush()
    client.put(f"{API}/schedules/{sch['id']}/days", headers=auth("admin"), json=WORKWEEK)
    assert _queued(db, world["emp_rabat"].id) > 0
    assert _queued(db, world["emp_meknes"].id) == 0


def test_hr_and_manager_read_schedules_only(client: TestClient, auth: AuthFor) -> None:
    sch = _schedule(client, auth)
    for who in ("hr", "manager"):
        assert client.get(f"{API}/schedules/{sch['id']}", headers=auth(who)).status_code == 200
        r = client.patch(f"{API}/schedules/{sch['id']}", headers=auth(who), json={"name": "y"})
        assert r.status_code == 403


def test_other_company_schedule_hidden(client: TestClient, auth: AuthFor) -> None:
    sch = _schedule(client, auth)
    assert client.get(f"{API}/schedules/{sch['id']}", headers=auth("admin_b")).status_code == 404


# --- Assignments ----------------------------------------------------------------


def test_overlapping_assignment_conflicts(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    sch = _schedule(client, auth)
    body = {
        "schedule_id": sch["id"],
        "target_type": "TEAM",
        "target_id": 0,
        "valid_from": "2026-01-01",
    }
    r = client.post(f"{API}/schedule-assignments", headers=auth("admin"), json=body)
    assert r.status_code == 422 and r.json()["code"] == "INVALID_TARGET"

    body |= {"target_type": "SITE", "target_id": world["rabat"].id, "valid_to": "2026-06-30"}
    assert (
        client.post(f"{API}/schedule-assignments", headers=auth("admin"), json=body).status_code
        == 201
    )
    body |= {"valid_from": "2026-06-01", "valid_to": None}
    r = client.post(f"{API}/schedule-assignments", headers=auth("admin"), json=body)
    assert r.status_code == 409 and r.json()["code"] == "SCHEDULE_ASSIGNMENT_OVERLAP"


def test_end_assignment_and_filter_on_date(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    sch = _schedule(client, auth)
    r = client.post(
        f"{API}/schedule-assignments",
        headers=auth("admin"),
        json={
            "schedule_id": sch["id"],
            "target_type": "SITE",
            "target_id": world["meknes"].id,
            "valid_from": "2026-01-01",
        },
    )
    a = r.json()
    assert a["target_name"] == "Meknès" and a["schedule_name"] == sch["name"]
    r = client.patch(
        f"{API}/schedule-assignments/{a['id']}",
        headers=auth("admin"),
        json={"valid_to": "2026-03-31"},
    )
    assert r.status_code == 200 and r.json()["valid_to"] == "2026-03-31"
    listed = client.get(
        f"{API}/schedule-assignments", params={"on": "2026-05-01"}, headers=auth("hr")
    ).json()
    assert listed["total"] == 0


def test_shift_assignment_defaults_rotation_anchor(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    sch = _schedule(
        client,
        auth,
        schedule_type="SHIFT",
        rotation_slots=1,
        rotation_slot_days=1,
        days=[{"rotation_index": 0, "start_time": "22:00", "end_time": "06:00"}],
    )
    r = client.post(
        f"{API}/schedule-assignments",
        headers=auth("admin"),
        json={
            "schedule_id": sch["id"],
            "target_type": "EMPLOYEE",
            "target_id": world["emp_rabat"].id,
            "valid_from": "2026-09-07",
        },
    )
    assert r.json()["rotation_anchor"] == "2026-09-07"


# --- Exceptions, absences, holidays -----------------------------------------------


def test_exception_needs_exactly_one_target(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    body = {"day": "2026-10-20", "working": False}
    assert (
        client.post(f"{API}/schedule-exceptions", headers=auth("admin"), json=body).status_code
        == 422
    )
    body["employee_id"] = world["emp_rabat"].id
    r = client.post(f"{API}/schedule-exceptions", headers=auth("admin"), json=body)
    assert r.status_code == 201
    r = client.post(f"{API}/schedule-exceptions", headers=auth("admin"), json=body)
    assert r.status_code == 409 and r.json()["code"] == "EXCEPTION_DUPLICATE"


def test_hr_records_absence_overlap_conflicts(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    body = {
        "employee_id": world["emp_rabat"].id,
        "absence_type": "LEAVE",
        "date_from": "2026-08-03",
        "date_to": "2026-08-14",
    }
    r = client.post(f"{API}/absences", headers=auth("hr"), json=body)
    assert r.status_code == 201
    absence = r.json()
    body |= {"date_from": "2026-08-14", "date_to": "2026-08-20", "absence_type": "SICK"}
    r = client.post(f"{API}/absences", headers=auth("hr"), json=body)
    assert r.status_code == 409 and r.json()["code"] == "ABSENCE_OVERLAP"
    # Deactivated absences no longer block.
    client.patch(f"{API}/absences/{absence['id']}/deactivate", headers=auth("hr"))
    assert client.post(f"{API}/absences", headers=auth("hr"), json=body).status_code == 201


def test_manager_sees_absences_in_scope_only(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    for emp in (world["emp_rabat"], world["emp_meknes"]):
        client.post(
            f"{API}/absences",
            headers=auth("hr"),
            json={
                "employee_id": emp.id,
                "absence_type": "MISSION",
                "date_from": "2026-07-01",
                "date_to": "2026-07-02",
            },
        )
    items = client.get(f"{API}/absences", headers=auth("manager")).json()["items"]
    assert [a["employee_id"] for a in items] == [world["emp_meknes"].id]


def test_holidays_copy_year(client: TestClient, auth: AuthFor) -> None:
    for day, label in (("2026-01-01", "Nouvel An"), ("2026-07-30", "Fête du Trône")):
        r = client.post(f"{API}/holidays", headers=auth("admin"), json={"day": day, "label": label})
        assert r.status_code == 201
    r = client.post(
        f"{API}/holidays", headers=auth("admin"), json={"day": "2026-01-01", "label": "x"}
    )
    assert r.status_code == 409 and r.json()["code"] == "HOLIDAY_DUPLICATE"

    r = client.post(
        f"{API}/holidays/copy-year",
        headers=auth("admin"),
        json={"from_year": 2026, "to_year": 2027},
    )
    assert [h["day"] for h in r.json()] == ["2027-01-01", "2027-07-30"]
    again = client.post(
        f"{API}/holidays/copy-year",
        headers=auth("admin"),
        json={"from_year": 2026, "to_year": 2027},
    )
    assert again.json() == []
    listed = client.get(f"{API}/holidays", params={"year": 2027}, headers=auth("manager")).json()
    assert listed["total"] == 2


def test_no_delete_routes() -> None:
    """FR-ORG-08: planning and rule records are deactivated or ended, never deleted."""
    methods = {m for r in app.routes if isinstance(r, APIRoute) for m in r.methods}
    assert "DELETE" not in methods
