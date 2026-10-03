"""Test fixtures: a real PostgreSQL database migrated with Alembic (SDD §12).

The test database is `<name>_test` on the server of MIGRATIONS_DATABASE_URL/DATABASE_URL
(override with TEST_DATABASE_URL). It is recreated once per run; each test runs inside a
transaction that is rolled back.
"""

import os
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.db import get_db
from app.core.ratelimit import login_limiter
from app.core.security import hash_secret
from app.main import app
from app.modules.org.models import AppUser, Assignment, Company, Employee, Site, UserScope

BACKEND_DIR = Path(__file__).resolve().parents[1]
PASSWORD = "Password-123"
PIN = "123456"
# Hashing with Argon2 is deliberately slow: hash the shared test secrets once.
PASSWORD_HASH = hash_secret(PASSWORD)
PIN_HASH = hash_secret(PIN)


def _test_url() -> str:
    if url := os.environ.get("TEST_DATABASE_URL"):
        return url
    settings = get_settings()
    base = make_url(settings.migrations_database_url or settings.database_url)
    return base.set(database=f"{base.database}_test").render_as_string(hide_password=False)


@pytest.fixture(scope="session")
def engine() -> Iterator[Engine]:
    url = make_url(_test_url())
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with admin.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{url.database}" WITH (FORCE)'))
        conn.execute(text(f'CREATE DATABASE "{url.database}"'))
    admin.dispose()

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", url.render_as_string(hide_password=False))
    command.upgrade(cfg, "head")

    eng = create_engine(url)
    yield eng
    eng.dispose()


@pytest.fixture
def db(engine: Engine) -> Iterator[Session]:
    connection = engine.connect()
    outer = connection.begin()
    session = Session(
        bind=connection, join_transaction_mode="create_savepoint", expire_on_commit=False
    )
    try:
        yield session
    finally:
        session.close()
        outer.rollback()
        connection.close()


@pytest.fixture
def client(db: Session) -> Iterator[TestClient]:
    app.dependency_overrides[get_db] = lambda: db
    login_limiter.reset()
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@dataclass
class Factory:
    db: Session
    client: TestClient
    _n: int = 0

    def _seq(self) -> int:
        self._n += 1
        return self._n

    def company(self, **kw: Any) -> Company:
        c = Company(name=kw.pop("name", f"Company {self._seq()}"), **kw)
        self.db.add(c)
        self.db.flush()
        return c

    def site(self, company: Company, **kw: Any) -> Site:
        values: dict[str, Any] = dict(
            name=f"Site {self._seq()}",
            site_type="HEAD_OFFICE",
            lat=34.020882,
            lng=-6.841650,
            radius_m=100,
        )
        values.update(kw)
        s = Site(company_id=company.id, **values)
        self.db.add(s)
        self.db.flush()
        return s

    def employee(self, company: Company, site: Site | None = None, **kw: Any) -> Employee:
        n = self._seq()
        values: dict[str, Any] = dict(
            matricule=f"M-{n}",
            first_name="Test",
            last_name=f"E{n}",
            mobile_login=f"login-{n}",
            pin_hash=PIN_HASH,
        )
        values.update(kw)
        e = Employee(company_id=company.id, **values)
        self.db.add(e)
        self.db.flush()
        if site is not None:
            self.db.add(
                Assignment(
                    employee_id=e.id, site_id=site.id, kind="PRINCIPAL", valid_from=date(2020, 1, 1)
                )
            )
            self.db.flush()
        return e

    def user(
        self,
        company: Company | None,
        roles: list[str],
        scopes: list[tuple[str, int]] | None = None,
        **kw: Any,
    ) -> AppUser:
        u = AppUser(
            company_id=company.id if company else None,
            email=kw.pop("email", f"user{self._seq()}@test.example"),
            full_name=kw.pop("full_name", "Test User"),
            password_hash=PASSWORD_HASH,
            roles=roles,
            **kw,
        )
        self.db.add(u)
        self.db.flush()
        for scope_type, scope_id in scopes or []:
            self.db.add(UserScope(user_id=u.id, scope_type=scope_type, scope_id=scope_id))
        self.db.flush()
        return u

    def login(self, user: AppUser) -> dict[str, str]:
        r = self.client.post("/api/v1/auth/login", json={"email": user.email, "password": PASSWORD})
        assert r.status_code == 200, r.text
        return {"Authorization": f"Bearer {r.json()['access_token']}"}

    def mobile_login(self, emp: Employee, device_uid: str = "device-uid-0001") -> dict[str, Any]:
        r = self.client.post(
            "/api/v1/auth/mobile/login",
            json={"login": emp.mobile_login, "pin": PIN, "device_uid": device_uid},
        )
        assert r.status_code == 200, r.text
        body = r.json()
        return {
            "headers": {"Authorization": f"Bearer {body['access_token']}"},
            "refresh_token": body["refresh_token"],
        }


@pytest.fixture
def f(db: Session, client: TestClient) -> Factory:
    return Factory(db, client)


@pytest.fixture
def world(f: Factory) -> dict[str, Any]:
    """Two companies; company A has Rabat and Meknès sites, staff of every role."""
    a, b = f.company(name="Company A"), f.company(name="Company B")
    rabat = f.site(a, name="Rabat", lat=34.020882, lng=-6.841650, radius_m=100)
    meknes = f.site(a, name="Meknès", lat=33.895, lng=-5.5547, radius_m=150)
    other = f.site(b, name="Other B")
    return {
        "a": a,
        "b": b,
        "rabat": rabat,
        "meknes": meknes,
        "other": other,
        "emp_rabat": f.employee(a, rabat, matricule="EMP-R"),
        "emp_meknes": f.employee(a, meknes, matricule="EMP-M"),
        "emp_b": f.employee(b, other, matricule="EMP-B"),
        "sa": f.user(None, ["SUPER_ADMIN"]),
        "admin": f.user(a, ["COMPANY_ADMIN"]),
        "hr": f.user(a, ["HR"]),
        "manager": f.user(a, ["MANAGER"], scopes=[("SITE", meknes.id)]),
        "admin_b": f.user(b, ["COMPANY_ADMIN"]),
    }


AuthFor = Callable[[str], dict[str, str]]


@pytest.fixture
def auth(f: Factory, world: dict[str, Any]) -> AuthFor:
    """auth('hr') → Authorization headers for that user of `world`."""
    cache: dict[str, dict[str, str]] = {}

    def _auth(key: str) -> dict[str, str]:
        if key not in cache:
            cache[key] = f.login(world[key])
        return cache[key]

    return _auth
