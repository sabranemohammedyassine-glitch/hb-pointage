"""Offline sync batch: T14, FR-SYN-02…05, BR-24."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.punch.models import Punch
from tests.conftest import AuthFor, Factory
from tests.integration.test_punch import RABAT, punch_body
from tests.integration.test_punch_policies import rules

API = "/api/v1"
H = 3_600_000
SYNC_MONO = 100 * H


@pytest.fixture
def mobile(f: Factory, world: dict[str, Any]) -> dict[str, Any]:
    return f.mobile_login(world["emp_rabat"])


def item(hours_ago: float, **kw: Any) -> dict[str, Any]:
    mono = SYNC_MONO - int(hours_ago * H)
    device_time = datetime.now(UTC) - timedelta(hours=hours_ago)
    return punch_body(mono_ms=mono, boot_count=4, device_time=device_time.isoformat(), **kw)


def sync(client: TestClient, mobile: dict[str, Any], items: list[dict[str, Any]], **kw: Any) -> Any:
    body = {"items": items, "sync_mono_ms": SYNC_MONO, "sync_boot_count": 4} | kw
    r = client.post(f"{API}/punches/sync", headers=mobile["headers"], json=body)
    assert r.status_code == 200, r.text
    return r.json()["items"]


def test_t14_offline_punch_synced_3h_later(
    client: TestClient, db: Session, mobile: dict[str, Any]
) -> None:
    body = item(3)
    [res] = sync(client, mobile, [body])
    assert res["result"] == "ACCEPTED", res
    assert res["punch"]["offline"] is True
    punch = db.get(Punch, res["punch"]["punch_id"])
    assert punch is not None and punch.offline
    delta = punch.server_received_at - punch.event_time
    assert abs(delta - timedelta(hours=3)) < timedelta(seconds=1)

    [again] = sync(client, mobile, [body])  # the phone never saw the answer
    assert again["result"] == "DUPLICATE"
    assert again["punch"]["punch_id"] == punch.id


def test_batch_keeps_order_and_isolates_refusals(
    client: TestClient, auth: AuthFor, mobile: dict[str, Any]
) -> None:
    rules(client, auth, out_of_zone_policy="BLOCK")
    far = {"lat": RABAT[0] + 0.01, "lng": RABAT[1]}
    results = sync(
        client,
        mobile,
        [item(5, type="IN", **far), item(4, type="IN"), item(1, type="OUT")],
    )
    assert [r["result"] for r in results] == ["REJECTED", "ACCEPTED", "ACCEPTED"]
    assert results[0]["error_code"] == "OUT_OF_ZONE"
    assert results[2]["punch"]["anomalies"] == []  # OUT pairs with the IN before it
    assert results[2]["punch"]["day"]["status"] in ("VALID", "PENDING_VALIDATION")


def test_reboot_uses_device_time_and_flags_clock_drift(
    client: TestClient, db: Session, mobile: dict[str, Any]
) -> None:
    body = item(2) | {"boot_count": 3}
    [res] = sync(client, mobile, [body], sync_device_time=datetime.now(UTC).isoformat())
    assert res["punch"]["anomalies"] == ["CLOCK_DRIFT"]
    punch = db.get(Punch, res["punch"]["punch_id"])
    assert punch is not None
    assert abs(punch.server_received_at - punch.event_time - timedelta(hours=2)) < timedelta(
        seconds=5
    )


def test_old_offline_punch_is_flagged(client: TestClient, mobile: dict[str, Any]) -> None:
    [res] = sync(client, mobile, [item(80)])
    assert "OFFLINE_LATE_SYNC" in res["punch"]["anomalies"]


def test_offline_auto_exit_is_uncertain(client: TestClient, mobile: dict[str, Any]) -> None:
    meta = {
        "first_out_at_mono_ms": SYNC_MONO - 2 * H,
        "confirmations": 3,
        "grace_min": 10,
        "certain": True,
    }
    results = sync(
        client,
        mobile,
        [item(6), item(2, type="OUT", source="AUTO_GEOFENCE", auto_exit_meta=meta)],
    )
    assert "AUTO_EXIT_UNCERTAIN" in results[1]["punch"]["anomalies"]


def test_uuid_of_another_employee_is_rejected_in_batch(
    client: TestClient, f: Factory, mobile: dict[str, Any], world: dict[str, Any]
) -> None:
    body = item(1)
    sync(client, mobile, [body])
    other = f.mobile_login(world["emp_meknes"], device_uid="device-other")
    [res] = sync(client, other, [body | {"client_uuid": body["client_uuid"]}])
    assert res["result"] == "REJECTED" and res["error_code"] == "CLIENT_UUID_CONFLICT"


def test_empty_batch_is_invalid(client: TestClient, mobile: dict[str, Any]) -> None:
    r = client.post(
        f"{API}/punches/sync",
        headers=mobile["headers"],
        json={"items": [], "sync_mono_ms": 1, "client": str(uuid.uuid4())},
    )
    assert r.status_code == 422
