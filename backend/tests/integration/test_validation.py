"""Overtime validation workflow: FR-VAL-01…07, BR-11, SDD §8.3, T16."""

from datetime import date
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance import service
from app.modules.attendance.models import AttendanceDay
from app.modules.audit.models import AuditLog
from tests.conftest import AuthFor
from tests.integration.test_attendance import API, SIEGE, add_punch, at, get_day

DAY = date(2026, 5, 12)


def setup(client: TestClient, auth: AuthFor, emp: Any, levels: int) -> None:
    r = client.post(f"{API}/rule-sets", headers=auth("admin"), json={"validation_levels": levels})
    assert r.status_code == 201, r.text
    sch = client.post(
        f"{API}/schedules",
        headers=auth("admin"),
        json={"name": "Siège", "schedule_type": "FIXED", "days": SIEGE},
    ).json()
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


def t13_day(db: Session, world: dict[str, Any], key: str = "emp_meknes") -> AttendanceDay:
    """The §8 reference day: 66 minutes of overtime candidate."""
    emp = world[key]
    site = world["meknes" if key == "emp_meknes" else "rabat"].id
    add_punch(db, emp, "IN", at(DAY, 8, 42), site)
    add_punch(db, emp, "OUT", at(DAY, 17, 48), site)
    computed = service.recompute_day(db, emp.id, DAY)
    assert computed.day is not None
    db.commit()
    assert computed.day.ot_candidate_min == 66 and computed.day.status == "PENDING_VALIDATION"
    return computed.day


def decide(
    client: TestClient, headers: dict[str, str], day_id: int, **body: Any
) -> tuple[int, dict[str, Any]]:
    r = client.post(f"{API}/attendance-days/{day_id}/ot-validations", headers=headers, json=body)
    return r.status_code, r.json()


def test_t16_two_level_validation(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    setup(client, auth, world["emp_meknes"], levels=2)
    day = t13_day(db, world)

    pending = client.get(f"{API}/ot-validations/pending", headers=auth("manager")).json()
    assert [row["day"]["id"] for row in pending["items"]] == [day.id]
    hr_queue = client.get(
        f"{API}/ot-validations/pending", headers=auth("hr"), params={"level": 2}
    ).json()
    assert hr_queue["total"] == 0  # waits for the manager first
    r = client.get(f"{API}/ot-validations/pending", headers=auth("hr"), params={"level": 3})
    assert r.status_code == 422

    status, detail = decide(
        client, auth("manager"), day.id, decision="ADJUST", minutes=45, comment="45 min justifiées"
    )
    assert status == 201, detail
    assert detail["validation_status"] == "MANAGER_APPROVED"
    assert detail["status"] == "PENDING_VALIDATION" and detail["ot_retained_min"] is None

    hr_queue = client.get(f"{API}/ot-validations/pending", headers=auth("hr")).json()
    (row,) = hr_queue["items"]
    assert row["manager_decision"]["minutes"] == 45 and row["validation_levels"] == 2

    status, detail = decide(client, auth("hr"), day.id, decision="APPROVE")
    assert status == 201, detail
    assert detail["validation_status"] == "APPROVED" and detail["status"] == "VALID"
    assert detail["ot_retained_min"] == 45
    assert detail["ot_retained_by_category"] == {"WORKDAY_DAY": 45}
    assert detail["ot_by_category"] == {"WORKDAY_DAY": 66}  # the candidate is kept
    assert [(v["level"], v["decision"], v["minutes"]) for v in detail["validations"]] == [
        (1, "ADJUST", 45),
        (2, "APPROVE", 45),
    ]
    logs = list(
        db.scalars(
            select(AuditLog)
            .where(AuditLog.entity == "attendance_day", AuditLog.entity_id == day.id)
            .order_by(AuditLog.id)
        )
    )
    assert [a.action for a in logs] == ["OT_VALIDATION_L1", "OT_VALIDATION_L2"]
    assert logs[0].user_id == world["manager"].id and logs[1].user_id == world["hr"].id
    assert logs[0].reason == "45 min justifiées"

    # A recalculation with the same candidate keeps the decision (BR-11).
    db.refresh(day)
    day.input_hash = "stale"
    db.commit()
    again = service.recompute_day(db, day.employee_id, DAY)
    assert again.day is not None
    assert (again.day.status, again.day.ot_retained_min) == ("VALID", 45)
    assert again.day.ot_retained_by_category == {"WORKDAY_DAY": 45}

    status, _ = decide(client, auth("hr"), day.id, decision="APPROVE")
    assert status == 409


def test_single_level_hr_only(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    setup(client, auth, world["emp_meknes"], levels=1)
    day = t13_day(db, world)
    status, err = decide(client, auth("manager"), day.id, decision="APPROVE")
    assert status == 409 and err["code"] == "SINGLE_LEVEL"
    assert client.get(f"{API}/ot-validations/pending", headers=auth("hr")).json()["total"] == 1
    status, detail = decide(client, auth("hr"), day.id, decision="APPROVE")
    assert status == 201
    assert (detail["validation_status"], detail["ot_retained_min"]) == ("APPROVED", 66)


def test_comments_and_bounds(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    setup(client, auth, world["emp_meknes"], levels=2)
    day = t13_day(db, world)
    status, err = decide(client, auth("manager"), day.id, decision="REJECT")
    assert status == 422 and err["code"] == "COMMENT_REQUIRED"
    status, err = decide(client, auth("manager"), day.id, decision="ADJUST", comment="x")
    assert status == 422 and err["code"] == "MINUTES_REQUIRED"
    status, err = decide(
        client, auth("manager"), day.id, decision="ADJUST", minutes=67, comment="x"
    )
    assert status == 422 and err["code"] == "MINUTES_ABOVE_CANDIDATE"
    status, detail = decide(
        client, auth("manager"), day.id, decision="REJECT", comment="Non demandé"
    )
    assert status == 201 and detail["validation_status"] == "MANAGER_REJECTED"

    # HR overriding the manager's rejection needs a reason (FR-VAL-03).
    status, err = decide(client, auth("hr"), day.id, decision="APPROVE")
    assert status == 422 and err["code"] == "COMMENT_REQUIRED"
    status, detail = decide(
        client, auth("hr"), day.id, decision="APPROVE", comment="Intervention urgente"
    )
    assert status == 201 and detail["ot_retained_min"] == 66


def test_hr_rejection_retains_nothing(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    setup(client, auth, world["emp_meknes"], levels=1)
    day = t13_day(db, world)
    status, detail = decide(client, auth("hr"), day.id, decision="REJECT", comment="Non autorisé")
    assert status == 201
    assert (detail["validation_status"], detail["ot_retained_min"]) == ("REJECTED", 0)
    assert detail["ot_retained_by_category"] == {} and detail["status"] == "VALID"


def test_changed_candidate_restarts_the_workflow(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    setup(client, auth, world["emp_meknes"], levels=1)
    day = t13_day(db, world)
    assert decide(client, auth("hr"), day.id, decision="APPROVE")[0] == 201
    out = next(
        p
        for p in client.get(f"{API}/attendance-days/{day.id}/detail", headers=auth("hr")).json()[
            "punches"
        ]
        if p["punch_type"] == "OUT"
    )
    r = client.post(
        f"{API}/attendance-days/{day.id}/corrections",
        headers=auth("hr"),
        json={
            "action": "ADJUST_TIME",
            "punch_id": out["id"],
            "event_time": at(DAY, 18, 30).isoformat(),
            "reason": "Heure de sortie réelle",
        },
    )
    assert r.status_code == 201, r.text
    d = get_day(client, auth, world["emp_meknes"], DAY)
    assert d["ot_candidate_min"] == 108
    assert (d["validation_status"], d["ot_retained_min"], d["status"]) == (
        "PENDING",
        None,
        "PENDING_VALIDATION",
    )


def test_t21_manager_cannot_validate_outside_scope(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    setup(client, auth, world["emp_rabat"], levels=2)
    day = t13_day(db, world, "emp_rabat")
    status, _ = decide(client, auth("manager"), day.id, decision="APPROVE")
    assert status == 403
    assert client.get(f"{API}/ot-validations/pending", headers=auth("manager")).json()["total"] == 0
