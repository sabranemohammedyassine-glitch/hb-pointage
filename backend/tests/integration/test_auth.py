"""Auth: FR-AUT-01/02/06, NFR-SEC-02/07, DE-SEC-01."""

from typing import Any

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.auth.models import Device, RefreshToken
from tests.conftest import PASSWORD, PIN, Factory

LOGIN = "/api/v1/auth/login"
MOBILE = "/api/v1/auth/mobile/login"
REFRESH = "/api/v1/auth/refresh"


def test_web_login_sets_httponly_refresh_cookie(client: TestClient, world: dict[str, Any]) -> None:
    r = client.post(LOGIN, json={"email": world["hr"].email, "password": PASSWORD})
    assert r.status_code == 200
    body = r.json()
    assert body["refresh_token"] is None  # web never sees the refresh token
    assert body["me"]["roles"] == ["HR"] and body["expires_in"] == 900
    cookie = r.headers["set-cookie"]
    assert "refresh_token=" in cookie and "HttpOnly" in cookie
    assert "Path=/api/v1/auth" in cookie and "SameSite=strict" in cookie


def test_web_login_is_case_insensitive_on_email(client: TestClient, world: dict[str, Any]) -> None:
    r = client.post(LOGIN, json={"email": world["hr"].email.upper(), "password": PASSWORD})
    assert r.status_code == 200


def test_bad_password_and_unknown_user_are_indistinguishable(
    client: TestClient, world: dict[str, Any]
) -> None:
    r1 = client.post(LOGIN, json={"email": world["hr"].email, "password": "wrong"})
    r2 = client.post(LOGIN, json={"email": "nobody@test.example", "password": "wrong"})
    assert r1.status_code == r2.status_code == 401
    assert r1.json()["code"] == r2.json()["code"] == "INVALID_CREDENTIALS"


def test_inactive_user_cannot_login(client: TestClient, db: Session, world: dict[str, Any]) -> None:
    world["hr"].active = False
    db.flush()
    r = client.post(LOGIN, json={"email": world["hr"].email, "password": PASSWORD})
    assert r.status_code == 403 and r.json()["code"] == "ACCOUNT_INACTIVE"


def test_login_rate_limited_after_5_attempts(client: TestClient, world: dict[str, Any]) -> None:
    for _ in range(5):
        r = client.post(LOGIN, json={"email": world["hr"].email, "password": "x"})
        assert r.status_code == 401
    r = client.post(LOGIN, json={"email": world["hr"].email, "password": PASSWORD})
    assert r.status_code == 429 and r.json()["code"] == "TOO_MANY_ATTEMPTS"


def test_refresh_cookie_rotation_and_reuse_detection(
    client: TestClient, world: dict[str, Any]
) -> None:
    client.post(LOGIN, json={"email": world["hr"].email, "password": PASSWORD})
    first = client.cookies.get("refresh_token")
    r = client.post(REFRESH)
    assert r.status_code == 200 and r.json()["access_token"]
    second = client.cookies.get("refresh_token")
    assert second and second != first

    # Replaying the rotated token revokes the whole family, including the new token.
    client.cookies.set("refresh_token", first, path="/api/v1/auth")
    assert client.post(REFRESH).status_code == 401
    client.cookies.set("refresh_token", second, path="/api/v1/auth")
    assert client.post(REFRESH).status_code == 401


def test_logout_revokes_refresh(client: TestClient, world: dict[str, Any]) -> None:
    client.post(LOGIN, json={"email": world["hr"].email, "password": PASSWORD})
    token = client.cookies.get("refresh_token")
    assert client.post("/api/v1/auth/logout").status_code == 204
    client.cookies.set("refresh_token", token, path="/api/v1/auth")
    assert client.post(REFRESH).status_code == 401


def test_me_requires_valid_token(client: TestClient, f: Factory, world: dict[str, Any]) -> None:
    assert client.get("/api/v1/auth/me").status_code == 401
    junk = {"Authorization": "Bearer junk"}
    assert client.get("/api/v1/auth/me", headers=junk).status_code == 401
    r = client.get("/api/v1/auth/me", headers=f.login(world["admin"]))
    assert r.status_code == 200 and r.json()["roles"] == ["COMPANY_ADMIN"]


def test_mobile_login_logs_device_and_refreshes_via_body(
    client: TestClient, db: Session, f: Factory, world: dict[str, Any]
) -> None:
    emp = world["emp_rabat"]
    session = f.mobile_login(emp, device_uid="pixel-7-abcdef")
    device = db.scalar(select(Device).where(Device.employee_id == emp.id))
    assert device is not None and device.device_uid == "pixel-7-abcdef"

    r = client.post(REFRESH, json={"refresh_token": session["refresh_token"]})
    assert r.status_code == 200
    assert r.json()["refresh_token"] and r.json()["refresh_token"] != session["refresh_token"]
    token = db.scalar(
        select(RefreshToken).where(
            RefreshToken.employee_id == emp.id, RefreshToken.revoked_at.is_(None)
        )
    )
    assert token is not None and token.device_id == device.id


def test_mobile_login_wrong_pin(client: TestClient, world: dict[str, Any]) -> None:
    r = client.post(
        MOBILE,
        json={
            "login": world["emp_rabat"].mobile_login,
            "pin": "000000",
            "device_uid": "device-uid-0001",
        },
    )
    assert r.status_code == 401


def test_inactive_employee_cannot_login_or_use_token(
    client: TestClient, db: Session, f: Factory, world: dict[str, Any]
) -> None:
    emp = world["emp_rabat"]
    session = f.mobile_login(emp)
    emp.active = False
    db.flush()
    # FR-AUT-06: the existing access token stops working immediately.
    assert client.get("/api/v1/me/today", headers=session["headers"]).status_code == 403
    r = client.post(
        MOBILE, json={"login": emp.mobile_login, "pin": PIN, "device_uid": "device-uid-0001"}
    )
    assert r.status_code == 403 and r.json()["code"] == "INACTIVE_EMPLOYEE"


def test_employee_token_cannot_call_web_endpoints(
    client: TestClient, f: Factory, world: dict[str, Any]
) -> None:
    session = f.mobile_login(world["emp_rabat"])
    assert client.get("/api/v1/employees", headers=session["headers"]).status_code == 403


def test_change_password(client: TestClient, f: Factory, world: dict[str, Any]) -> None:
    headers = f.login(world["hr"])
    r = client.post(
        "/api/v1/auth/change-password",
        headers=headers,
        json={"current_password": PASSWORD, "new_password": "A-new-password-1"},
    )
    assert r.status_code == 204
    r = client.post(LOGIN, json={"email": world["hr"].email, "password": "A-new-password-1"})
    assert r.status_code == 200
