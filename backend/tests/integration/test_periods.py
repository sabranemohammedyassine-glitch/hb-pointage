"""Payroll period lock and rule changes: FR-CAL-07/11, FR-PLN-07, T18."""

from datetime import date
from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance import service
from app.modules.attendance.models import AttendanceDay
from app.modules.audit.models import AuditLog
from tests.conftest import AuthFor
from tests.integration.test_attendance import API, SIEGE, add_punch, at

APRIL, MAY = date(2026, 4, 14), date(2026, 5, 12)


def setup(client: TestClient, auth: AuthFor, emp: Any, **rules: Any) -> dict[str, Any]:
    r = client.post(f"{API}/rule-sets", headers=auth("admin"), json=rules)
    assert r.status_code == 201, r.text
    sch = client.post(
        f"{API}/schedules",
        headers=auth("admin"),
        json={"name": "Siège", "schedule_type": "FIXED", "days": SIEGE},
    ).json()
    client.post(
        f"{API}/schedule-assignments",
        headers=auth("admin"),
        json={
            "schedule_id": sch["id"],
            "target_type": "EMPLOYEE",
            "target_id": emp.id,
            "valid_from": "2026-01-01",
        },
    )
    return dict(r.json())


def reference_day(db: Session, world: dict[str, Any], day: date) -> AttendanceDay:
    emp = world["emp_rabat"]
    add_punch(db, emp, "IN", at(day, 8, 42), world["rabat"].id)
    add_punch(db, emp, "OUT", at(day, 17, 48), world["rabat"].id)
    computed = service.recompute_day(db, emp.id, day)
    assert computed.day is not None
    db.commit()
    return computed.day


def drain(db: Session) -> None:
    while service.drain(db):
        pass


def lock(client: TestClient, auth: AuthFor, month: str, **body: Any) -> Any:
    body.setdefault("reason", "Clôture de la paie")
    return client.post(f"{API}/periods/{month}/lock", headers=auth("hr"), json=body)


def test_t18_rule_change_recalculates_the_open_period_only(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    rs = setup(client, auth, world["emp_rabat"], ot_validation="AUTOMATIC")
    april, may = reference_day(db, world, APRIL), reference_day(db, world, MAY)
    assert (april.ot_candidate_min, may.ot_candidate_min) == (66, 66)
    assert april.status == "VALID"

    r = lock(client, auth, "2026-04")
    assert r.status_code == 201, r.text
    db.refresh(april)
    assert april.locked and april.status == "LOCKED"

    r = client.patch(
        f"{API}/rule-sets/{rs['id']}",
        headers=auth("admin"),
        json={"overtime_mode": "AFTER_SCHEDULED_END", "effective_from": "2026-04-01"},
    )
    assert r.status_code == 200, r.text
    drain(db)
    db.refresh(april)
    db.refresh(may)
    assert (may.ot_candidate_min, may.rule_set_version) == (78, 2)
    assert (april.ot_candidate_min, april.rule_set_version, april.status) == (66, 1, "LOCKED")

    r = client.post(
        f"{API}/periods/2026-04/unlock", headers=auth("hr"), json={"reason": "Rappel de paie"}
    )
    assert r.status_code == 200 and r.json()["queued"] > 0
    drain(db)
    db.refresh(april)
    assert (april.ot_candidate_min, april.rule_set_version) == (78, 2)
    assert april.status == "VALID" and not april.locked

    actions = list(
        db.scalars(
            select(AuditLog.action).where(AuditLog.entity == "period_lock").order_by(AuditLog.id)
        )
    )
    assert actions == ["LOCK", "UNLOCK"]


def test_lock_refused_while_days_need_review(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    setup(client, auth, world["emp_rabat"])  # overtime requires validation
    day = reference_day(db, world, MAY)
    assert day.status == "PENDING_VALIDATION"
    r = lock(client, auth, "2026-05")
    assert r.status_code == 409 and r.json()["code"] == "PERIOD_NOT_READY"
    assert r.json()["days"] == 1
    r = lock(client, auth, "2026-05", force=True)
    assert r.status_code == 201
    assert lock(client, auth, "2026-05", force=True).status_code == 409  # already locked
    periods = client.get(f"{API}/periods", headers=auth("hr")).json()
    assert [p["month"] for p in periods] == ["2026-05-01"]
    assert periods[0]["locked_by_name"] == world["hr"].full_name
    # Validation is refused on a locked day as well.
    r = client.post(
        f"{API}/attendance-days/{day.id}/ot-validations",
        headers=auth("hr"),
        json={"decision": "APPROVE"},
    )
    assert r.status_code == 409 and r.json()["code"] == "PERIOD_LOCKED"


def test_lock_permissions_and_input(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    assert lock(client, auth, "2026-13").status_code == 422
    r = client.post(
        f"{API}/periods/2026-04/lock", headers=auth("manager"), json={"reason": "Clôture"}
    )
    assert r.status_code == 403
    r = client.post(
        f"{API}/periods/2026-04/unlock", headers=auth("hr"), json={"reason": "Rien à rouvrir"}
    )
    assert r.status_code == 404
    r = client.post(f"{API}/periods/2026-04/lock", headers=auth("hr"), json={"reason": ""})
    assert r.status_code == 422
