"""Walking-skeleton punch: FR-PNT-01/04/05, FR-PNT-09 idempotency, DR-01 immutability."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.exc import ProgrammingError
from sqlalchemy.orm import Session

from app.modules.punch.models import Punch, RejectedPunchAttempt
from tests.conftest import Factory

API = "/api/v1"
RABAT = (34.020882, -6.841650)


def punch_body(**kw: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "client_uuid": str(uuid.uuid4()),
        "type": "IN",
        "source": "MANUAL",
        "device_time": datetime.now(UTC).isoformat(),
        "mono_ms": 523_344_120,
        "boot_count": 17,
        "lat": RABAT[0] + 0.0001,
        "lng": RABAT[1],
        "accuracy_m": 12.5,
        "mock_location": False,
    }
    body.update(kw)
    return body


@pytest.fixture
def mobile(f: Factory, world: dict[str, Any]) -> dict[str, Any]:
    return f.mobile_login(world["emp_rabat"])


def test_punch_in_is_stored_with_server_time_and_distance(
    client: TestClient, db: Session, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    body = punch_body(device_time="2020-01-01T00:00:00+00:00")  # phone clock is wrong
    r = client.post(f"{API}/punches", headers=mobile["headers"], json=body)
    assert r.status_code == 201, r.text
    out = r.json()
    # T15: the server time is kept and the wrong phone clock is recorded (BR-24).
    assert out["result"] == "ACCEPTED_WITH_ANOMALY" and out["anomalies"] == ["CLOCK_DRIFT"]
    assert out["site"] == {"id": world["rabat"].id, "name": "Rabat"}
    assert out["distance_m"] == pytest.approx(11.1, abs=0.5)

    punch = db.get(Punch, out["punch_id"])
    assert punch is not None
    assert punch.event_time == punch.server_received_at  # CON-5: server time is authoritative
    assert punch.device_time.year == 2020 and punch.source == "MANUAL"
    assert punch.mono_ms == 523_344_120 and punch.device_id is not None


def test_replay_is_idempotent(client: TestClient, db: Session, mobile: dict[str, Any]) -> None:
    body = punch_body()
    first = client.post(f"{API}/punches", headers=mobile["headers"], json=body)
    again = client.post(f"{API}/punches", headers=mobile["headers"], json=body)
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["duplicate"] is True and again.json()["result"] == "DUPLICATE"
    assert again.json()["punch_id"] == first.json()["punch_id"]
    count = db.scalar(
        text("SELECT count(*) FROM punch WHERE client_uuid = :u"), {"u": body["client_uuid"]}
    )
    assert count == 1


def test_client_uuid_of_another_employee_conflicts(
    client: TestClient, f: Factory, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    body = punch_body()
    client.post(f"{API}/punches", headers=mobile["headers"], json=body)
    other = f.mobile_login(world["emp_meknes"], device_uid="device-uid-0002")
    r = client.post(f"{API}/punches", headers=other["headers"], json=body)
    assert r.status_code == 409


def test_out_of_zone_and_mock_are_flagged_by_default(
    client: TestClient, mobile: dict[str, Any]
) -> None:
    r = client.post(
        f"{API}/punches",
        headers=mobile["headers"],
        json=punch_body(lat=RABAT[0] + 0.01, mock_location=True),
    )
    assert r.status_code == 201
    assert r.json()["result"] == "ACCEPTED_WITH_ANOMALY"
    assert r.json()["anomalies"] == ["OUT_OF_ZONE", "MOCK_LOCATION"]


def test_no_gps_is_flagged(client: TestClient, mobile: dict[str, Any]) -> None:
    r = client.post(
        f"{API}/punches",
        headers=mobile["headers"],
        json=punch_body(lat=None, lng=None, accuracy_m=None),
    )
    assert r.status_code == 201 and r.json()["anomalies"] == ["GPS_UNAVAILABLE"]


def test_no_assignment_is_rejected_and_logged(
    client: TestClient, db: Session, f: Factory, world: dict[str, Any]
) -> None:
    lonely = f.employee(world["a"])  # no assignment
    session = f.mobile_login(lonely)
    r = client.post(f"{API}/punches", headers=session["headers"], json=punch_body())
    assert r.status_code == 422
    assert r.json()["code"] == "NO_ASSIGNMENT" and r.json()["result"] == "REJECTED"
    attempt = db.scalar(
        select(RejectedPunchAttempt).where(RejectedPunchAttempt.employee_id == lonely.id)
    )
    assert attempt is not None and attempt.reason == "NO_ASSIGNMENT"


def test_server_sources_are_refused_from_clients(
    client: TestClient, mobile: dict[str, Any]
) -> None:
    r = client.post(
        f"{API}/punches", headers=mobile["headers"], json=punch_body(source="AUTO_SAFETY_CLOSE")
    )
    assert r.status_code == 422


def test_web_user_cannot_punch(client: TestClient, f: Factory, world: dict[str, Any]) -> None:
    r = client.post(f"{API}/punches", headers=f.login(world["hr"]), json=punch_body())
    assert r.status_code == 403


def test_me_today_status_follows_punches(
    client: TestClient, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    h = mobile["headers"]
    today = client.get(f"{API}/me/today", headers=h).json()
    assert today["status"] == "NOT_PUNCHED"
    assert today["sites"][0]["id"] == world["rabat"].id
    assert today["sites"][0]["radius_m"] == 100

    client.post(f"{API}/punches", headers=h, json=punch_body(type="IN"))
    assert client.get(f"{API}/me/today", headers=h).json()["status"] == "PRESENT"
    client.post(f"{API}/punches", headers=h, json=punch_body(type="OUT"))
    assert client.get(f"{API}/me/today", headers=h).json()["status"] == "EXITED"


def test_punch_table_is_append_only_for_app_role(
    client: TestClient, db: Session, mobile: dict[str, Any]
) -> None:
    """DE-SEC-06 / DR-01: the API's DB role cannot UPDATE or DELETE punches."""
    r = client.post(f"{API}/punches", headers=mobile["headers"], json=punch_body())
    punch_id = r.json()["punch_id"]
    for stmt in (
        "UPDATE punch SET lat = 0 WHERE id = :id",
        "DELETE FROM punch WHERE id = :id",
        "UPDATE audit_log SET action = 'X' WHERE id = :id",
    ):
        with pytest.raises(ProgrammingError, match="permission denied"), db.begin_nested():
            db.execute(text("SET LOCAL ROLE app_rw"))
            db.execute(text(stmt), {"id": punch_id})
    with db.begin_nested():
        db.execute(text("SET LOCAL ROLE app_rw"))
        assert db.scalar(text("SELECT count(*) FROM punch WHERE id = :id"), {"id": punch_id}) == 1
