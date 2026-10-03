"""Mobile façade: FR-MOB-02…06, FR-SYN-06, NFR-LEG-03."""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from tests.conftest import AuthFor, Factory
from tests.integration.test_attendance import setup_siege
from tests.integration.test_punch import punch_body

API = "/api/v1"


@pytest.fixture
def mobile(f: Factory, world: dict[str, Any]) -> dict[str, Any]:
    return f.mobile_login(world["emp_rabat"])


def next_monday() -> date:
    d = date.today() + timedelta(days=1)
    while d.isoweekday() != 1:
        d += timedelta(days=1)
    return d


def test_today_carries_schedule_settings_and_status(
    client: TestClient, auth: AuthFor, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    setup_siege(client, auth, world["emp_rabat"])
    h = mobile["headers"]
    today = client.get(f"{API}/me/today", headers=h).json()
    assert today["status"] == "NOT_PUNCHED" and today["consent_at"] is None
    assert today["settings"]["auto_exit_grace_min"] == 10
    assert today["settings"]["auto_exit_confirmations"] == 3
    working = date.fromisoformat(today["date"]).isoweekday() <= 5
    assert today["schedule"]["kind"] == ("WORKING" if working else "REST")

    client.post(f"{API}/punches", headers=h, json=punch_body())
    today = client.get(f"{API}/me/today", headers=h).json()
    assert today["status"] == "PRESENT" and today["day"]["status"] == "PRESENT"
    assert today["last_punch"]["source"] == "MANUAL"


def test_out_without_in_shows_anomaly(client: TestClient, mobile: dict[str, Any]) -> None:
    client.post(f"{API}/punches", headers=mobile["headers"], json=punch_body(type="OUT"))
    today = client.get(f"{API}/me/today", headers=mobile["headers"]).json()
    assert today["status"] == "ANOMALY" and "MISSING_IN" in today["day"]["anomalies"]


def test_schedule_two_weeks(
    client: TestClient, auth: AuthFor, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    setup_siege(client, auth, world["emp_rabat"])
    monday = next_monday()
    r = client.get(
        f"{API}/me/schedule",
        params={"from": monday.isoformat(), "to": (monday + timedelta(days=13)).isoformat()},
        headers=mobile["headers"],
    )
    assert r.status_code == 200, r.text
    days = r.json()
    assert len(days) == 14
    assert [d["kind"] for d in days[:7]] == ["WORKING"] * 5 + ["REST"] * 2
    assert days[0]["expected_in"].startswith(monday.isoformat()) and days[0]["break_minutes"] == 30
    too_long = client.get(
        f"{API}/me/schedule",
        params={"from": monday.isoformat(), "to": (monday + timedelta(days=31)).isoformat()},
        headers=mobile["headers"],
    )
    assert too_long.status_code == 400


def test_history(client: TestClient, mobile: dict[str, Any]) -> None:
    h = mobile["headers"]
    client.post(f"{API}/punches", headers=h, json=punch_body())
    client.post(f"{API}/punches", headers=h, json=punch_body(type="OUT"))
    items = client.get(f"{API}/me/punches", headers=h).json()
    assert [i["type"] for i in items] == ["OUT", "IN"]
    assert items[0]["site_name"] == "Rabat" and items[0]["source"] == "MANUAL"


def test_context_cache(
    client: TestClient, auth: AuthFor, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    setup_siege(client, auth, world["emp_rabat"])
    cache = client.get(f"{API}/me/context-cache", headers=mobile["headers"]).json()
    assert len(cache["days"]) == 7
    assert cache["days"][0]["sites"][0]["radius_m"] == 100
    assert {d["schedule"]["kind"] for d in cache["days"]} == {"WORKING", "REST"}
    assert cache["settings"]["gps_max_accuracy_m"] == 100


def test_consent_is_recorded_once(client: TestClient, db: Session, mobile: dict[str, Any]) -> None:
    h = mobile["headers"]
    first = client.post(f"{API}/me/consent", headers=h).json()
    again = client.post(f"{API}/me/consent", headers=h).json()
    assert first["consent_at"] == again["consent_at"]
    assert client.get(f"{API}/me/today", headers=h).json()["consent_at"] is not None
    logs = db.scalars(select(AuditLog).where(AuditLog.action == "CONSENT"))
    assert len(list(logs)) == 1
