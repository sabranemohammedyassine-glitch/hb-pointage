"""Anomaly queue, day detail and corrections: FR-ANO-02…06, FR-VAL-06, T17."""

from datetime import date
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance import service
from app.modules.attendance.models import Anomaly, AttendanceDay, Correction
from app.modules.audit.models import AuditLog
from app.modules.punch.models import Punch
from tests.conftest import AuthFor
from tests.integration.test_attendance import API, add_punch, at, get_day, setup_siege

DAY = date(2026, 5, 12)


def compute(db: Session, emp: Any, day: date = DAY) -> AttendanceDay:
    computed = service.recompute_day(db, emp.id, day)
    assert computed.day is not None
    db.commit()
    return computed.day


def correct(
    client: TestClient, headers: dict[str, str], day_id: int, **body: Any
) -> tuple[int, dict[str, Any]]:
    body.setdefault("reason", "Oubli de pointage confirmé par le chef de site")
    r = client.post(f"{API}/attendance-days/{day_id}/corrections", headers=headers, json=body)
    return r.status_code, r.json()


def codes(detail: dict[str, Any], status: str = "OPEN") -> list[str]:
    return [a["code"] for a in detail["all_anomalies"] if a["status"] == status]


def test_t17_hr_adds_a_missing_exit(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp, hr = world["emp_rabat"], world["hr"]
    setup_siege(client, auth, emp)
    raw_in = add_punch(db, emp, "IN", at(DAY, 8, 30), world["rabat"].id)
    day = compute(db, emp)
    assert day.status == "TO_REVIEW"
    assert [a.code for a in day_anomalies(db, day)] == ["MISSING_OUT"]

    status, detail = correct(
        client,
        auth("hr"),
        day.id,
        action="ADD_PUNCH",
        punch_type="OUT",
        event_time=at(DAY, 16, 30).isoformat(),
    )
    assert status == 201, detail
    assert detail["status"] == "VALID" and detail["net_min"] == 450
    assert codes(detail) == [] and codes(detail, "RESOLVED") == ["MISSING_OUT"]
    resolved = next(a for a in detail["all_anomalies"] if a["code"] == "MISSING_OUT")
    assert resolved["resolved_by"] == hr.id

    # The raw punch is untouched; the added one is a new HR_CORRECTION row.
    db.refresh(raw_in)
    assert raw_in.event_time == at(DAY, 8, 30) and raw_in.source == "MANUAL"
    added = [p for p in detail["punches"] if p["source"] == "HR_CORRECTION"]
    assert len(added) == 1 and added[0]["punch_type"] == "OUT"

    # Correction and audit hold old value, new value, user, date and reason (FR-ANO-04).
    (c,) = detail["corrections"]
    assert c["action"] == "ADD_PUNCH" and c["old_value"] is None
    assert c["new_value"]["punch_type"] == "OUT" and c["user_id"] == hr.id
    assert c["reason"].startswith("Oubli") and c["created_at"]
    log = db.scalar(
        select(AuditLog).where(
            AuditLog.entity == "attendance_day",
            AuditLog.entity_id == day.id,
            AuditLog.action == "CORRECTION_ADD_PUNCH",
        )
    )
    assert log is not None and log.user_id == hr.id and log.reason and log.at
    assert log.new_value and log.new_value["correction_id"] == c["id"]
    assert [a["action"] for a in detail["audit"]] == ["CORRECTION_ADD_PUNCH"]


def day_anomalies(db: Session, day: AttendanceDay) -> list[Anomaly]:
    stmt = select(Anomaly).where(Anomaly.attendance_day_id == day.id, Anomaly.status == "OPEN")
    return list(db.scalars(stmt.order_by(Anomaly.id)))


def test_reason_is_mandatory(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    add_punch(db, emp, "IN", at(DAY, 8, 30), world["rabat"].id)
    day = compute(db, emp)
    body = {"action": "ADD_PUNCH", "punch_type": "OUT", "event_time": at(DAY, 16, 30).isoformat()}
    for reason in ("", "   "):
        status, _ = correct(client, auth("hr"), day.id, **(body | {"reason": reason}))
        assert status == 422
    status, err = correct(client, auth("hr"), day.id, action="ADD_PUNCH", punch_type="OUT")
    assert status == 422, err  # event_time missing
    assert db.scalar(select(Correction.id)) is None


def test_adjust_then_revert(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    add_punch(db, emp, "IN", at(DAY, 8, 30), world["rabat"].id)
    out = add_punch(db, emp, "OUT", at(DAY, 18, 30), world["rabat"].id)
    day = compute(db, emp)
    assert day.ot_candidate_min == 120

    status, detail = correct(
        client,
        auth("hr"),
        day.id,
        action="ADJUST_TIME",
        punch_id=out.id,
        event_time=at(DAY, 16, 30).isoformat(),
    )
    assert status == 201, detail
    assert detail["ot_candidate_min"] == 0 and detail["status"] == "VALID"
    row = next(p for p in detail["punches"] if p["id"] == out.id)
    assert row["adjusted"] and row["event_time"] != row["effective_time"]
    (c,) = detail["corrections"]
    assert c["old_value"]["event_time"].startswith("2026-05-12T18:30")
    db.refresh(out)
    assert out.event_time == at(DAY, 18, 30)

    r = client.post(
        f"{API}/corrections/{c['id']}/revert", headers=auth("hr"), json={"reason": "Erreur"}
    )
    assert r.status_code == 200 and r.json()["reverted"]
    assert get_day(client, auth, emp, DAY)["ot_candidate_min"] == 120
    again = client.post(
        f"{API}/corrections/{c['id']}/revert", headers=auth("hr"), json={"reason": "Erreur"}
    )
    assert again.status_code == 409


def test_neutralize_a_stray_punch(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    add_punch(db, emp, "IN", at(DAY, 8, 30), world["rabat"].id)
    stray = add_punch(db, emp, "OUT", at(DAY, 9, 0), world["rabat"].id)
    add_punch(db, emp, "OUT", at(DAY, 16, 30), world["rabat"].id)
    day = compute(db, emp)
    assert day.status == "TO_REVIEW"

    status, detail = correct(client, auth("hr"), day.id, action="NEUTRALIZE", punch_id=stray.id)
    assert status == 201, detail
    assert detail["status"] == "VALID" and detail["net_min"] == 450
    assert next(p for p in detail["punches"] if p["id"] == stray.id)["removed"]
    status, _ = correct(client, auth("hr"), day.id, action="NEUTRALIZE", punch_id=stray.id)
    assert status == 409
    # A punch of another employee cannot be used.
    other = add_punch(db, world["emp_meknes"], "IN", at(DAY, 8, 0), world["meknes"].id)
    status, _ = correct(client, auth("hr"), day.id, action="NEUTRALIZE", punch_id=other.id)
    assert status == 422


def test_dismiss_a_blocking_anomaly_then_revert(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    add_punch(db, emp, "OUT", at(DAY, 16, 30), world["rabat"].id)
    day = compute(db, emp)
    (anomaly,) = day_anomalies(db, day)
    assert anomaly.code == "MISSING_IN" and day.status == "TO_REVIEW"

    status, detail = correct(
        client, auth("hr"), day.id, action="DISMISS_ANOMALY", anomaly_id=anomaly.id
    )
    assert status == 201, detail
    assert detail["status"] == "VALID" and codes(detail, "DISMISSED") == ["MISSING_IN"]
    status, _ = correct(client, auth("hr"), day.id, action="DISMISS_ANOMALY", anomaly_id=anomaly.id)
    assert status == 409

    (c,) = detail["corrections"]
    r = client.post(
        f"{API}/corrections/{c['id']}/revert", headers=auth("hr"), json={"reason": "Revu"}
    )
    assert r.status_code == 200
    back = get_day(client, auth, emp, DAY)
    assert back["status"] == "TO_REVIEW"
    assert [a["status"] for a in back["anomalies"]] == ["OPEN"]


def test_mark_absence_and_change_site(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    day = compute(db, emp)
    assert day.status == "ABSENT"

    status, detail = correct(client, auth("hr"), day.id, action="MARK_ABSENCE", absence_type="SICK")
    assert status == 201, detail
    assert detail["status"] == "EXCUSED" and codes(detail, "RESOLVED") == ["ABSENT"]

    status, detail = correct(
        client, auth("hr"), day.id, action="CHANGE_SITE", site_id=world["meknes"].id
    )
    assert status == 201 and detail["site_id"] == world["meknes"].id
    assert detail["site"]["name"] == "Meknès"
    status, _ = correct(client, auth("hr"), day.id, action="CHANGE_SITE", site_id=world["other"].id)
    assert status == 422  # another company's site


def test_manager_correction_waits_for_hr(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_meknes"]
    setup_siege(client, auth, emp)
    add_punch(db, emp, "IN", at(DAY, 8, 30), world["meknes"].id)
    day = compute(db, emp)
    body = {"action": "ADD_PUNCH", "punch_type": "OUT", "event_time": at(DAY, 16, 30).isoformat()}

    # Not allowed by the rule set (manager_can_correct = false).
    status, _ = correct(client, auth("manager"), day.id, **body)
    assert status == 403
    rs = client.get(f"{API}/rule-sets", headers=auth("admin")).json()["items"][0]
    r = client.patch(
        f"{API}/rule-sets/{rs['id']}",
        headers=auth("admin"),
        json={"manager_can_correct": True, "effective_from": "2026-01-01"},
    )
    assert r.status_code == 200, r.text
    service.recompute_day(db, emp.id, DAY)  # the day now uses the new version
    db.commit()

    status, detail = correct(client, auth("manager"), day.id, **body)
    assert status == 201, detail
    (c,) = detail["corrections"]
    assert c["status"] == "PENDING_HR" and detail["status"] == "TO_REVIEW"
    assert not [p for p in detail["punches"] if p["source"] == "HR_CORRECTION"]

    pending = client.get(f"{API}/corrections", headers=auth("hr")).json()
    assert [x["id"] for x in pending["items"]] == [c["id"]]
    assert (
        client.post(f"{API}/corrections/{c['id']}/confirm", headers=auth("manager")).status_code
        == 403
    )
    r = client.post(f"{API}/corrections/{c['id']}/confirm", headers=auth("hr"))
    assert r.status_code == 200 and r.json()["status"] == "ACTIVE"
    assert get_day(client, auth, emp, DAY)["status"] == "VALID"
    r = client.post(
        f"{API}/corrections/{c['id']}/reject", headers=auth("hr"), json={"reason": "Non"}
    )
    assert r.status_code == 409


def test_t21_manager_cannot_correct_outside_scope(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]  # the manager is scoped to Meknès
    setup_siege(client, auth, emp)
    add_punch(db, emp, "IN", at(DAY, 8, 30), world["rabat"].id)
    day = compute(db, emp)
    status, _ = correct(
        client,
        auth("manager"),
        day.id,
        action="ADD_PUNCH",
        punch_type="OUT",
        event_time=at(DAY, 16, 30).isoformat(),
    )
    assert status == 403
    assert (
        client.get(f"{API}/attendance-days/{day.id}/detail", headers=auth("manager")).status_code
        == 403
    )
    queue = client.get(f"{API}/anomalies", headers=auth("manager")).json()
    assert queue["total"] == 0
    admin_b = client.get(f"{API}/attendance-days/{day.id}/detail", headers=auth("admin_b"))
    assert admin_b.status_code == 404


def test_anomaly_queue_filters(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    rabat, meknes = world["emp_rabat"], world["emp_meknes"]
    setup_siege(client, auth, rabat)
    add_punch(db, rabat, "IN", at(DAY, 8, 30), world["rabat"].id)
    compute(db, rabat)
    assert service.recompute_day(db, meknes.id, DAY).day is None  # nothing to calculate
    queue = client.get(f"{API}/anomalies", headers=auth("hr")).json()
    assert queue["total"] == 1
    row = queue["items"][0]
    assert row["codes"] == ["MISSING_OUT"] and row["blocking_count"] == 1
    assert row["day"]["employee_id"] == rabat.id
    params: dict[str, Any] = {"code": "ABSENT"}
    assert client.get(f"{API}/anomalies", headers=auth("hr"), params=params).json()["total"] == 0
    params = {"site_id": world["meknes"].id}
    assert client.get(f"{API}/anomalies", headers=auth("hr"), params=params).json()["total"] == 0
    params = {"date_from": "2026-05-13"}
    assert client.get(f"{API}/anomalies", headers=auth("hr"), params=params).json()["total"] == 0


def test_locked_day_refuses_corrections(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    emp = world["emp_rabat"]
    setup_siege(client, auth, emp)
    add_punch(db, emp, "IN", at(DAY, 8, 30), world["rabat"].id)
    day = compute(db, emp)
    r = client.post(
        f"{API}/periods/2026-05/lock",
        headers=auth("hr"),
        json={"reason": "Clôture de mai", "force": True},
    )
    assert r.status_code == 201, r.text
    status, err = correct(
        client,
        auth("hr"),
        day.id,
        action="ADD_PUNCH",
        punch_type="OUT",
        event_time=at(DAY, 16, 30).isoformat(),
    )
    assert status == 409 and err["code"] == "PERIOD_LOCKED"
    assert db.scalar(select(Punch.id).where(Punch.source == "HR_CORRECTION")) is None
