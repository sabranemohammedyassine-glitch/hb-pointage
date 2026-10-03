"""Rule sets: FR-CAL-03…06, versioning (FR-CAL-08, SDD §5.4)."""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from tests.conftest import AuthFor

API = "/api/v1"


def _create(client: TestClient, auth: AuthFor, **body: Any) -> dict[str, Any]:
    r = client.post(f"{API}/rule-sets", headers=auth("admin"), json=body)
    assert r.status_code == 201, r.text
    return r.json()


def test_create_uses_srs_defaults(client: TestClient, auth: AuthFor, world: dict[str, Any]) -> None:
    rs = _create(client, auth)
    assert rs["version"] == 1 and rs["current"] is True
    assert rs["company_id"] == world["a"].id
    assert rs["overtime_mode"] == "NET_SURPLUS" and rs["late_mode"] == "FULL"
    assert (rs["weekly_base_min"], rs["monthly_base_min"]) == (2640, 11460)
    assert (rs["night_start"], rs["night_end"], rs["rest_weekday"]) == ("21:00:00", "06:00:00", 7)
    pct = {c["code"]: c["premium_pct"] for c in rs["categories"]}
    assert pct == {
        "WORKDAY_DAY": "25.00",
        "WORKDAY_NIGHT": "50.00",
        "REST_DAY": "50.00",
        "REST_NIGHT": "100.00",
        "HOLIDAY_DAY": "50.00",
        "HOLIDAY_NIGHT": "100.00",
    }


def test_update_inserts_next_version(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    v1 = _create(client, auth)
    r = client.patch(
        f"{API}/rule-sets/{v1['id']}",
        headers=auth("admin"),
        json={"overtime_mode": "AFTER_SCHEDULED_END"},
    )
    assert r.status_code == 200
    v2 = r.json()
    assert v2["id"] != v1["id"] and v2["version"] == 2 and v2["current"] is True
    assert v2["overtime_mode"] == "AFTER_SCHEDULED_END"
    assert len(v2["categories"]) == 6  # copied from v1

    old = client.get(f"{API}/rule-sets/{v1['id']}", headers=auth("hr")).json()
    assert old["overtime_mode"] == "NET_SURPLUS" and old["current"] is False
    db.refresh(world["a"])
    assert world["a"].default_rule_set_id == v2["id"]
    assert db.scalar(
        select(AuditLog).where(AuditLog.entity == "rule_set", AuditLog.entity_id == v2["id"])
    )


def test_current_filter(client: TestClient, auth: AuthFor) -> None:
    v1 = _create(client, auth)
    client.patch(f"{API}/rule-sets/{v1['id']}", headers=auth("admin"), json={"late_mode": "FULL"})
    r = client.get(f"{API}/rule-sets", params={"current": True}, headers=auth("manager"))
    assert [x["version"] for x in r.json()["items"]] == [2]


def test_duplicate_category_slot_rejected(client: TestClient, auth: AuthFor) -> None:
    cat = {"label": "x", "day_kind": "REST", "band": "DAY", "premium_pct": "50"}
    r = client.post(
        f"{API}/rule-sets",
        headers=auth("admin"),
        json={"categories": [{**cat, "code": "A1"}, {**cat, "code": "B1"}]},
    )
    assert r.status_code == 422


def test_hr_reads_but_cannot_write(client: TestClient, auth: AuthFor) -> None:
    v1 = _create(client, auth)
    assert client.get(f"{API}/rule-sets/{v1['id']}", headers=auth("hr")).status_code == 200
    assert client.post(f"{API}/rule-sets", headers=auth("hr"), json={}).status_code == 403
    r = client.patch(f"{API}/rule-sets/{v1['id']}", headers=auth("hr"), json={})
    assert r.status_code == 403


def test_other_company_is_hidden(client: TestClient, auth: AuthFor) -> None:
    v1 = _create(client, auth)
    assert client.get(f"{API}/rule-sets/{v1['id']}", headers=auth("admin_b")).status_code == 404
