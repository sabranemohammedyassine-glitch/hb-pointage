"""Organisation API: FR-ORG-01…08, FR-AUT-03/04/07 (early T21 slice)."""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.auth.models import RefreshToken
from tests.conftest import PASSWORD, AuthFor, Factory

API = "/api/v1"

SITE = {
    "name": "Dépôt Kénitra",
    "site_type": "DEPOT",
    "lat": 34.2610,
    "lng": -6.5802,
    "radius_m": 120,
    "city": "Kénitra",
}


# --- Companies ----------------------------------------------------------------


def test_super_admin_creates_company(client: TestClient, auth: AuthFor) -> None:
    r = client.post(
        f"{API}/companies",
        headers=auth("sa"),
        json={"name": "New Co", "ice": "001", "timezone": "Africa/Casablanca"},
    )
    assert r.status_code == 201 and r.json()["active"] is True


def test_company_admin_cannot_create_company(client: TestClient, auth: AuthFor) -> None:
    r = client.post(f"{API}/companies", headers=auth("admin"), json={"name": "X"})
    assert r.status_code == 403


def test_company_admin_sees_only_own_company(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    r = client.get(f"{API}/companies", headers=auth("admin"))
    assert [c["id"] for c in r.json()["items"]] == [world["a"].id]
    assert client.get(f"{API}/companies/{world['b'].id}", headers=auth("admin")).status_code == 404


def test_invalid_timezone_rejected(client: TestClient, auth: AuthFor) -> None:
    r = client.post(
        f"{API}/companies", headers=auth("sa"), json={"name": "X", "timezone": "Mars/Olympus"}
    )
    assert r.status_code == 422 and r.json()["code"] == "VALIDATION_ERROR"


# --- Sites --------------------------------------------------------------------


def test_company_admin_creates_site_in_own_company(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    r = client.post(f"{API}/sites", headers=auth("admin"), json=SITE)
    assert r.status_code == 201
    assert r.json()["company_id"] == world["a"].id and r.json()["radius_m"] == 120


def test_company_admin_cannot_target_other_company(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    r = client.post(
        f"{API}/sites", headers=auth("admin"), json={**SITE, "company_id": world["b"].id}
    )
    assert r.status_code == 403


def test_super_admin_must_name_company(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    assert client.post(f"{API}/sites", headers=auth("sa"), json=SITE).status_code == 422
    r = client.post(f"{API}/sites", headers=auth("sa"), json={**SITE, "company_id": world["b"].id})
    assert r.status_code == 201


def test_hr_cannot_create_site(client: TestClient, auth: AuthFor) -> None:
    assert client.post(f"{API}/sites", headers=auth("hr"), json=SITE).status_code == 403


def test_site_validation(client: TestClient, auth: AuthFor) -> None:
    for bad in ({"radius_m": 0}, {"lat": 95}, {"site_type": "CASTLE"}):
        r = client.post(f"{API}/sites", headers=auth("admin"), json={**SITE, **bad})
        assert r.status_code == 422, bad


def test_update_and_deactivate_site_is_audited(
    client: TestClient, db: Session, auth: AuthFor, world: dict[str, Any]
) -> None:
    site = world["rabat"]
    r = client.patch(f"{API}/sites/{site.id}", headers=auth("admin"), json={"radius_m": 250})
    assert r.status_code == 200 and r.json()["radius_m"] == 250
    r = client.patch(f"{API}/sites/{site.id}/deactivate", headers=auth("admin"))
    assert r.status_code == 200 and r.json()["active"] is False

    rows = db.scalars(
        select(AuditLog)
        .where(AuditLog.entity == "site", AuditLog.entity_id == site.id)
        .order_by(AuditLog.id)
    ).all()
    assert [a.action for a in rows] == ["UPDATE", "DEACTIVATE"]
    assert rows[0].old_value == {"radius_m": 100} and rows[0].new_value == {"radius_m": 250}
    assert rows[0].user_id == world["admin"].id


def test_no_delete_endpoints(client: TestClient, auth: AuthFor, world: dict[str, Any]) -> None:
    """FR-ORG-08: referenced entities are deactivated, never deleted."""
    for path in (
        f"/sites/{world['rabat'].id}",
        f"/employees/{world['emp_rabat'].id}",
        f"/companies/{world['a'].id}",
    ):
        assert client.delete(f"{API}{path}", headers=auth("sa")).status_code == 405


# --- Employees & assignments ---------------------------------------------------


def test_hr_creates_employee_with_principal_site_and_generated_pin(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    r = client.post(
        f"{API}/employees",
        headers=auth("hr"),
        json={
            "matricule": "EMP-100",
            "first_name": "Salma",
            "last_name": "Bennani",
            "mobile_login": "salma",
            "principal_site_id": world["rabat"].id,
            "hire_date": "2026-10-01",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["has_pin"] is True and len(body["generated_pin"]) == 6
    assert body["principal_site"] == {"id": world["rabat"].id, "name": "Rabat"}

    r = client.post(
        f"{API}/auth/mobile/login",
        json={"login": "salma", "pin": body["generated_pin"], "device_uid": "device-uid-0001"},
    )
    assert r.status_code == 200


def test_matricule_unique_per_company(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    payload = {"matricule": "EMP-R", "first_name": "A", "last_name": "B"}
    r = client.post(f"{API}/employees", headers=auth("hr"), json=payload)
    assert r.status_code == 409 and r.json()["code"] == "MATRICULE_TAKEN"
    # Same matricule in another company is fine.
    r = client.post(
        f"{API}/employees", headers=auth("admin_b"), json={**payload, "matricule": "EMP-R"}
    )
    assert r.status_code == 201


def test_principal_site_must_belong_to_company(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    r = client.post(
        f"{API}/employees",
        headers=auth("hr"),
        json={
            "matricule": "X1",
            "first_name": "A",
            "last_name": "B",
            "principal_site_id": world["other"].id,
        },
    )
    assert r.status_code == 422 and r.json()["code"] == "INVALID_SITE"


def test_overlapping_principal_assignment_rejected_temporary_allowed(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    emp = world["emp_rabat"]  # principal at Rabat from 2020-01-01, open-ended
    url = f"{API}/employees/{emp.id}/assignments"
    r = client.post(
        url,
        headers=auth("hr"),
        json={"site_id": world["meknes"].id, "kind": "PRINCIPAL", "valid_from": "2026-11-01"},
    )
    assert r.status_code == 409 and r.json()["code"] == "ASSIGNMENT_OVERLAP"

    r = client.post(
        url,
        headers=auth("hr"),
        json={
            "site_id": world["meknes"].id,
            "kind": "TEMPORARY",
            "valid_from": "2026-11-01",
            "valid_to": "2026-11-05",
        },
    )
    assert r.status_code == 201

    # Close the principal assignment, then a new principal one may start after it.
    principal = next(
        a for a in client.get(url, headers=auth("hr")).json() if a["kind"] == "PRINCIPAL"
    )
    r = client.patch(
        f"{url}/{principal['id']}", headers=auth("hr"), json={"valid_to": "2026-10-31"}
    )
    assert r.status_code == 200
    r = client.post(
        url,
        headers=auth("hr"),
        json={"site_id": world["meknes"].id, "kind": "PRINCIPAL", "valid_from": "2026-11-01"},
    )
    assert r.status_code == 201
    history = client.get(url, headers=auth("hr")).json()
    assert len(history) == 3  # full history is kept (FR-ORG-05)


def test_assignment_period_validation(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    r = client.post(
        f"{API}/employees/{world['emp_rabat'].id}/assignments",
        headers=auth("hr"),
        json={
            "site_id": world["meknes"].id,
            "kind": "TEMPORARY",
            "valid_from": "2026-11-05",
            "valid_to": "2026-11-01",
        },
    )
    assert r.status_code == 422


def test_deactivate_employee_revokes_sessions(
    client: TestClient, db: Session, f: Factory, auth: AuthFor, world: dict[str, Any]
) -> None:
    emp = world["emp_rabat"]
    f.mobile_login(emp)
    r = client.patch(f"{API}/employees/{emp.id}/deactivate", headers=auth("hr"))
    assert r.status_code == 200 and r.json()["active"] is False
    live = db.scalars(
        select(RefreshToken).where(
            RefreshToken.employee_id == emp.id, RefreshToken.revoked_at.is_(None)
        )
    ).all()
    assert live == []


def test_reset_credentials_admin_only(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    url = f"{API}/employees/{world['emp_rabat'].id}/reset-credentials"
    assert client.post(url, headers=auth("hr"), json={}).status_code == 403
    r = client.post(url, headers=auth("admin"), json={"pin": "4321"})
    assert r.status_code == 200 and r.json()["pin"] == "4321"


def test_employee_list_filters(client: TestClient, auth: AuthFor, world: dict[str, Any]) -> None:
    r = client.get(f"{API}/employees", headers=auth("hr"), params={"site_id": world["meknes"].id})
    assert [e["matricule"] for e in r.json()["items"]] == ["EMP-M"]
    r = client.get(f"{API}/employees", headers=auth("hr"), params={"q": "emp-r"})
    assert [e["matricule"] for e in r.json()["items"]] == ["EMP-R"]
    r = client.get(f"{API}/employees", headers=auth("hr"), params={"size": 1})
    assert r.json()["total"] == 2 and len(r.json()["items"]) == 1


# --- Manager scope (FR-AUT-04, early T21) -----------------------------------------


def test_manager_sees_only_scoped_sites_and_employees(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    h = auth("manager")  # scoped to Meknès
    sites = client.get(f"{API}/sites", headers=h).json()["items"]
    assert [s["name"] for s in sites] == ["Meknès"]
    emps = client.get(f"{API}/employees", headers=h).json()["items"]
    assert [e["matricule"] for e in emps] == ["EMP-M"]
    # T21: a Meknès manager cannot read a Rabat employee.
    r = client.get(f"{API}/employees/{world['emp_rabat'].id}", headers=h)
    assert r.status_code == 403
    # Another company's employee is not disclosed at all.
    assert client.get(f"{API}/employees/{world['emp_b'].id}", headers=h).status_code == 404


def test_manager_is_read_only(client: TestClient, auth: AuthFor, world: dict[str, Any]) -> None:
    r = client.patch(
        f"{API}/employees/{world['emp_meknes'].id}",
        headers=auth("manager"),
        json={"job_title": "X"},
    )
    assert r.status_code == 403


def test_manager_scope_via_team(
    client: TestClient, f: Factory, auth: AuthFor, world: dict[str, Any]
) -> None:
    r = client.post(
        f"{API}/teams", headers=auth("admin"), json={"name": "Night", "site_id": world["rabat"].id}
    )
    team_id = r.json()["id"]
    r = client.post(
        f"{API}/teams/{team_id}/members",
        headers=auth("admin"),
        json={"employee_id": world["emp_rabat"].id, "valid_from": "2020-01-01"},
    )
    assert r.status_code == 201
    mgr = f.user(world["a"], ["MANAGER"], scopes=[("TEAM", team_id)])
    h = f.login(mgr)
    emps = client.get(f"{API}/employees", headers=h).json()["items"]
    assert [e["matricule"] for e in emps] == ["EMP-R"]
    assert [t["id"] for t in client.get(f"{API}/teams", headers=h).json()["items"]] == [team_id]


# --- Teams --------------------------------------------------------------------


def test_team_membership_overlap(client: TestClient, auth: AuthFor, world: dict[str, Any]) -> None:
    team_id = client.post(f"{API}/teams", headers=auth("admin"), json={"name": "T"}).json()["id"]
    url = f"{API}/teams/{team_id}/members"
    body = {"employee_id": world["emp_rabat"].id, "valid_from": "2026-10-01"}
    assert client.post(url, headers=auth("admin"), json=body).status_code == 201
    r = client.post(url, headers=auth("admin"), json={**body, "valid_from": "2026-12-01"})
    assert r.status_code == 409 and r.json()["code"] == "MEMBERSHIP_OVERLAP"
    other = client.post(
        url,
        headers=auth("admin"),
        json={"employee_id": world["emp_b"].id, "valid_from": "2026-10-01"},
    )
    assert other.status_code == 422  # employee of another company


# --- Users & scopes -----------------------------------------------------------


def test_company_admin_manages_users_but_not_super_admins(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    h = auth("admin")
    r = client.post(
        f"{API}/users",
        headers=h,
        json={
            "email": "new.manager@test.example",
            "full_name": "New Manager",
            "password": "Long-enough-pass",
            "roles": ["MANAGER"],
        },
    )
    assert r.status_code == 201 and r.json()["company_id"] == world["a"].id
    user_id = r.json()["id"]

    r = client.put(
        f"{API}/users/{user_id}/scopes",
        headers=h,
        json={"items": [{"scope_type": "SITE", "scope_id": world["rabat"].id}]},
    )
    assert r.status_code == 200 and r.json()[0]["name"] == "Rabat"
    r = client.put(
        f"{API}/users/{user_id}/scopes",
        headers=h,
        json={"items": [{"scope_type": "SITE", "scope_id": world["other"].id}]},
    )
    assert r.status_code == 422

    r = client.post(
        f"{API}/users",
        headers=h,
        json={
            "email": "evil@test.example",
            "full_name": "Evil",
            "password": "Long-enough-pass",
            "roles": ["SUPER_ADMIN"],
        },
    )
    assert r.status_code == 403
    assert client.get(f"{API}/users/{world['sa'].id}", headers=h).status_code == 404
    assert client.get(f"{API}/users/{world['admin_b'].id}", headers=h).status_code == 404


def test_duplicate_email(client: TestClient, auth: AuthFor, world: dict[str, Any]) -> None:
    r = client.post(
        f"{API}/users",
        headers=auth("admin"),
        json={
            "email": world["hr"].email,
            "full_name": "Dup",
            "password": "Long-enough-pass",
            "roles": ["HR"],
        },
    )
    assert r.status_code == 409 and r.json()["code"] == "EMAIL_TAKEN"


def test_admin_password_reset_and_deactivation(
    client: TestClient, auth: AuthFor, world: dict[str, Any]
) -> None:
    hr = world["hr"]
    r = client.patch(
        f"{API}/users/{hr.id}", headers=auth("admin"), json={"password": "Brand-new-pass-1"}
    )
    assert r.status_code == 200
    assert (
        client.post(f"{API}/auth/login", json={"email": hr.email, "password": PASSWORD}).status_code
        == 401
    )
    r = client.patch(f"{API}/users/{hr.id}/deactivate", headers=auth("admin"))
    assert r.json()["active"] is False
    r = client.patch(f"{API}/users/{world['admin'].id}/deactivate", headers=auth("admin"))
    assert r.status_code == 422  # cannot deactivate self


def test_users_endpoints_admin_only(client: TestClient, auth: AuthFor) -> None:
    assert client.get(f"{API}/users", headers=auth("hr")).status_code == 403
