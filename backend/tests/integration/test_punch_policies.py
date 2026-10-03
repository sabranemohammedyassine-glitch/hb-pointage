"""Punch policies at ingest: T07, T08, T09, T12, T15, FR-PNT-08/10/11, FR-EXT-08."""

from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.org.models import Assignment
from app.modules.punch.models import Punch, RejectedPunchAttempt
from tests.conftest import AuthFor, Factory
from tests.integration.test_attendance import add_punch
from tests.integration.test_punch import RABAT, punch_body

API = "/api/v1"
FAR = {"lat": RABAT[0] + 0.01, "lng": RABAT[1]}  # about 1.1 km away
NO_GPS = {"lat": None, "lng": None, "accuracy_m": None}


@pytest.fixture
def mobile(f: Factory, world: dict[str, Any]) -> dict[str, Any]:
    return f.mobile_login(world["emp_rabat"])


def rules(client: TestClient, auth: AuthFor, **params: Any) -> None:
    r = client.post(f"{API}/rule-sets", headers=auth("admin"), json=params)
    assert r.status_code == 201, r.text


def post(client: TestClient, mobile: dict[str, Any], **kw: Any) -> Any:
    return client.post(f"{API}/punches", headers=mobile["headers"], json=punch_body(**kw))


def rejected(db: Session, emp_id: int) -> list[str]:
    rows = db.scalars(
        select(RejectedPunchAttempt.reason).where(RejectedPunchAttempt.employee_id == emp_id)
    )
    return list(rows)


# --- T07 out of zone -------------------------------------------------------------------


def test_t07_block_refuses_an_out_of_zone_in_and_logs_it(
    client: TestClient, db: Session, auth: AuthFor, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    rules(client, auth, out_of_zone_policy="BLOCK")
    r = post(client, mobile, **FAR)
    assert r.status_code == 422
    assert r.json()["code"] == "OUT_OF_ZONE" and r.json()["result"] == "REJECTED"
    assert rejected(db, world["emp_rabat"].id) == ["OUT_OF_ZONE"]
    attempt = db.scalar(select(RejectedPunchAttempt))
    assert attempt is not None and attempt.site_id == world["rabat"].id
    assert attempt.distance_m is not None and attempt.distance_m > 1000
    assert db.scalar(select(Punch).where(Punch.employee_id == world["emp_rabat"].id)) is None


def test_t07_out_of_zone_exit_is_accepted_even_when_blocking(
    client: TestClient, auth: AuthFor, mobile: dict[str, Any]
) -> None:
    rules(client, auth, out_of_zone_policy="BLOCK")
    assert post(client, mobile).status_code == 201
    r = post(client, mobile, type="OUT", **FAR)
    assert r.status_code == 201 and r.json()["anomalies"] == ["OUT_OF_ZONE"]


def test_t07_site_policy_overrides_the_rule_set(
    client: TestClient, db: Session, auth: AuthFor, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    rules(client, auth, out_of_zone_policy="BLOCK")
    world["rabat"].out_of_zone_policy = "ACCEPT_WITH_ANOMALY"
    db.flush()
    r = post(client, mobile, **FAR)
    assert r.status_code == 201 and r.json()["result"] == "ACCEPTED_WITH_ANOMALY"


# --- T08 GPS unavailable / inaccurate ----------------------------------------------------


def test_t08_refuse_mode(
    client: TestClient, db: Session, auth: AuthFor, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    rules(client, auth, gps_policy="REFUSE", gps_max_accuracy_m=50)
    r = post(client, mobile, **NO_GPS)
    assert r.status_code == 422 and r.json()["code"] == "GPS_UNAVAILABLE"
    r = post(client, mobile, accuracy_m=80)
    assert r.status_code == 422 and r.json()["code"] == "GPS_INACCURATE"
    assert rejected(db, world["emp_rabat"].id) == ["GPS_UNAVAILABLE", "GPS_INACCURATE"]
    assert post(client, mobile, accuracy_m=20).status_code == 201


def test_t08_anomaly_mode(client: TestClient, auth: AuthFor, mobile: dict[str, Any]) -> None:
    rules(client, auth, gps_max_accuracy_m=50)
    r = post(client, mobile, accuracy_m=80)
    assert r.status_code == 201 and r.json()["anomalies"] == ["GPS_INACCURATE"]


# --- T09 double punch ----------------------------------------------------------------------


def test_t09_second_tap_is_a_duplicate_not_stored(
    client: TestClient, db: Session, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    first = post(client, mobile)
    again = post(client, mobile)  # new client UUID, a few ms later
    assert first.status_code == 201 and again.status_code == 200
    assert again.json()["result"] == "DUPLICATE"
    assert again.json()["punch_id"] == first.json()["punch_id"]
    count = len(list(db.scalars(select(Punch).where(Punch.employee_id == world["emp_rabat"].id))))
    assert count == 1


def test_t09_out_without_in_is_flagged_missing_in(
    client: TestClient, mobile: dict[str, Any]
) -> None:
    r = post(client, mobile, type="OUT")
    assert r.status_code == 201 and r.json()["anomalies"] == ["MISSING_IN"]
    assert r.json()["day"]["status"] == "TO_REVIEW"


# --- T12 site change ------------------------------------------------------------------------


def test_t12_site_follows_the_assignment_of_the_event_date(
    client: TestClient, db: Session, f: Factory, world: dict[str, Any]
) -> None:
    emp = f.employee(world["a"])
    today = date.today()
    db.add_all(
        [
            Assignment(
                employee_id=emp.id,
                site_id=world["rabat"].id,
                kind="PRINCIPAL",
                valid_from=date(2020, 1, 1),
                valid_to=today - timedelta(days=10),
            ),
            Assignment(
                employee_id=emp.id,
                site_id=world["meknes"].id,
                kind="PRINCIPAL",
                valid_from=today - timedelta(days=9),
            ),
        ]
    )
    db.flush()
    session = f.mobile_login(emp, device_uid="device-t12")
    r = post(client, session, lat=33.895, lng=-5.5547)
    assert r.status_code == 201 and r.json()["site"]["name"] == "Meknès"
    assert r.json()["anomalies"] == []
    # At the old site the punch is checked against the Meknès zone.
    r = post(client, session, type="OUT")
    assert r.json()["site"]["name"] == "Meknès" and "OUT_OF_ZONE" in r.json()["anomalies"]


# --- T15, mock location, automatic exits -------------------------------------------------


def test_t15_shifted_phone_clock(client: TestClient, db: Session, mobile: dict[str, Any]) -> None:
    shifted = (datetime.now(UTC) + timedelta(minutes=20)).isoformat()
    r = post(client, mobile, device_time=shifted)
    assert r.json()["anomalies"] == ["CLOCK_DRIFT"]
    punch = db.get(Punch, r.json()["punch_id"])
    assert punch is not None and punch.event_time == punch.server_received_at


def test_t19_mock_location_is_an_anomaly_on_the_day(
    client: TestClient, mobile: dict[str, Any], auth: AuthFor, world: dict[str, Any]
) -> None:
    r = post(client, mobile, mock_location=True)
    assert r.json()["anomalies"] == ["MOCK_LOCATION"]
    days = client.get(
        f"{API}/attendance-days",
        params={"employee_id": world["emp_rabat"].id},
        headers=auth("hr"),
    ).json()["items"]
    detail = client.get(f"{API}/attendance-days/{days[0]['id']}", headers=auth("hr")).json()
    assert [a["code"] for a in detail["anomalies"]] == ["MOCK_LOCATION"]


def present_since_an_hour(db: Session, world: dict[str, Any]) -> None:
    when = datetime.now(UTC) - timedelta(hours=1)
    add_punch(db, world["emp_rabat"], "IN", when, world["rabat"].id)


def auto_exit(certain: bool) -> dict[str, Any]:
    first_out = datetime.now(UTC) - timedelta(minutes=10)
    return {
        "source": "AUTO_GEOFENCE",
        "device_time": first_out.isoformat(),
        "type": "OUT",
        "mono_ms": 1_000_000,
        "auto_exit_meta": {
            "first_out_at_mono_ms": 1_000_000,
            "confirmations": 3 if certain else 1,
            "max_accuracy_m": 20,
            "grace_min": 10,
            "certain": certain,
            "sent_at_mono_ms": 1_000_000 + 10 * 60_000,
        },
        **FAR,
    }


def test_certain_auto_exit_is_dated_at_the_first_out_fix(
    client: TestClient, db: Session, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    present_since_an_hour(db, world)
    r = post(client, mobile, **auto_exit(certain=True))
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["source"] == "AUTO_GEOFENCE" and body["anomalies"] == []
    punch = db.get(Punch, body["punch_id"])
    assert punch is not None
    assert punch.server_received_at - punch.event_time == timedelta(minutes=10)
    assert punch.auto_exit_meta is not None and punch.auto_exit_meta["confirmations"] == 3


def test_uncertain_auto_exit_is_flagged(
    client: TestClient, db: Session, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    present_since_an_hour(db, world)
    r = post(client, mobile, **auto_exit(certain=False))
    assert "AUTO_EXIT_UNCERTAIN" in r.json()["anomalies"]
    assert r.json()["day"]["status"] == "TO_REVIEW"


def test_auto_in_is_refused(client: TestClient, mobile: dict[str, Any]) -> None:
    body = auto_exit(certain=True) | {"type": "IN"}
    assert post(client, mobile, **body).status_code == 422


# --- staff listings ------------------------------------------------------------------------


def test_raw_and_rejected_listings_are_scoped(
    client: TestClient, f: Factory, auth: AuthFor, world: dict[str, Any]
) -> None:
    rules(client, auth, out_of_zone_policy="BLOCK")
    rabat = f.mobile_login(world["emp_rabat"])
    meknes = f.mobile_login(world["emp_meknes"], device_uid="device-m")
    post(client, rabat)
    post(client, rabat, **FAR)  # refused
    post(client, meknes, lat=33.895, lng=-5.5547)

    hr = client.get(f"{API}/punches", headers=auth("hr")).json()
    assert hr["total"] == 2
    manager = client.get(f"{API}/punches", headers=auth("manager")).json()
    assert [p["employee_id"] for p in manager["items"]] == [world["emp_meknes"].id]
    other = client.get(f"{API}/punches", headers=auth("admin_b")).json()
    assert other["total"] == 0

    refused = client.get(f"{API}/punches/rejected", headers=auth("hr")).json()
    assert [r["reason"] for r in refused["items"]] == ["OUT_OF_ZONE"]
    assert client.get(f"{API}/punches/rejected", headers=auth("manager")).status_code == 403
