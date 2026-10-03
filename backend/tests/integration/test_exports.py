"""Exports: FR-EXP-01…04, FR-VAL-05, T21 (scope)."""

import csv
import io
from datetime import date, timedelta
from typing import Any

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.attendance import service
from app.modules.audit.models import AuditLog
from tests.conftest import AuthFor
from tests.integration.test_attendance import API, add_punch, at
from tests.integration.test_reporting import setup

MAY = {"date_from": "2026-05-01", "date_to": "2026-05-31"}


def month_of_work(client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session) -> None:
    """Rabat: an approved day (60 min kept of 60) and a pending one; Meknès: one day."""
    rabat, meknes = world["emp_rabat"], world["emp_meknes"]
    setup(client, auth, [rabat, meknes])
    first, second = date(2026, 5, 11), date(2026, 5, 12)
    for day in (first, second):
        add_punch(db, rabat, "IN", at(day, 8, 30), world["rabat"].id)
        add_punch(db, rabat, "OUT", at(day, 17, 30), world["rabat"].id)
        service.recompute_day(db, rabat.id, day)
    add_punch(db, meknes, "IN", at(first, 8, 30), world["meknes"].id)
    add_punch(db, meknes, "OUT", at(first, 16, 30), world["meknes"].id)
    computed = service.recompute_day(db, meknes.id, first)
    assert computed.day is not None
    db.commit()
    day_id = client.get(
        f"{API}/attendance-days",
        headers=auth("hr"),
        params={
            "employee_id": rabat.id,
            "date_from": first.isoformat(),
            "date_to": first.isoformat(),
        },
    ).json()["items"][0]["id"]
    r = client.post(
        f"{API}/attendance-days/{day_id}/ot-validations",
        headers=auth("hr"),
        json={"decision": "APPROVE"},
    )
    assert r.status_code == 201, r.text


def export(
    client: TestClient, headers: dict[str, str], report: str, fmt: str, **params: Any
) -> Any:
    return client.get(
        f"{API}/exports/{report}", headers=headers, params={"format": fmt, **MAY, **params}
    )


def parse_csv(content: bytes) -> tuple[list[list[str]], list[list[str]]]:
    text = content.decode("utf-8")
    assert text.startswith("﻿")
    rows = list(csv.reader(io.StringIO(text.lstrip("﻿")), delimiter=";"))
    meta = [r for r in rows if r and r[0].startswith("#")]
    table = [r for r in rows if r and not r[0].startswith("#")]
    return meta, table


def test_daily_csv(client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session) -> None:
    month_of_work(client, auth, world, db)
    r = export(client, auth("hr"), "daily", "csv")
    assert r.status_code == 200, r.text
    assert r.headers["content-type"].startswith("text/csv")
    assert 'filename="presence_daily_2026-05-01_2026-05-31.csv"' in r.headers["content-disposition"]
    meta, table = parse_csv(r.content)
    labels = [m[0] for m in meta]
    for label in ("# Généré le", "# Par", "# Filtres", "# Version(s) des règles", "# Période"):
        assert label in labels
    assert dict((m[0], m[1]) for m in meta if len(m) > 1)["# Par"] == world["hr"].full_name
    header, *rows = table
    assert header[:3] == ["Matricule", "Employé", "Date"] and "HS retenues" in header
    assert len(rows) == 3
    retained = header.index("HS retenues")
    by_key = {(row[0], row[2]): row for row in rows}
    assert by_key[("EMP-R", "11/05/2026")][retained] == "1:00"  # approved
    assert by_key[("EMP-R", "12/05/2026")][retained] == "0:00"  # still pending (FR-VAL-05)
    assert by_key[("EMP-R", "11/05/2026")][header.index("Entrée réelle")] == "08:30"

    log = db.scalar(select(AuditLog).where(AuditLog.action == "EXPORT"))
    assert log is not None and log.new_value is not None
    assert log.new_value["report"] == "daily" and log.new_value["rows"] == 3


def test_monthly_xlsx(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    month_of_work(client, auth, world, db)
    r = export(client, auth("hr"), "monthly", "xlsx")
    assert r.status_code == 200, r.text
    ws = load_workbook(io.BytesIO(r.content)).active
    assert ws is not None
    values = [list(row) for row in ws.iter_rows(values_only=True)]
    assert values[0][0] == "Rapport mensuel de présence"
    header_at = next(i for i, row in enumerate(values) if row[0] == "Matricule")
    header = values[header_at]
    rows = {row[0]: row for row in values[header_at + 1 :]}
    assert set(rows) == {"EMP-R", "EMP-M"}
    rabat = rows["EMP-R"]
    assert rabat[header.index("Jours travaillés")] == 2
    assert rabat[header.index("HS candidates")] == timedelta(minutes=120)
    assert rabat[header.index("HS retenues")] == timedelta(minutes=60)
    workday_day = next(
        i for i, h in enumerate(header) if str(h).startswith("HS jour ouvrable (jour)")
    )
    assert "+25 %" in header[workday_day]
    assert rabat[workday_day] == timedelta(minutes=60)
    assert ws.cell(header_at + 2, header.index("HS retenues") + 1).number_format == "[h]:mm"


def test_pdf(client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session) -> None:
    month_of_work(client, auth, world, db)
    for report in ("daily", "monthly"):
        r = export(client, auth("hr"), report, "pdf")
        assert r.status_code == 200
        assert r.headers["content-type"] == "application/pdf"
        assert r.content.startswith(b"%PDF")
    empty = export(client, auth("hr"), "daily", "pdf", date_from="2026-01-01", date_to="2026-01-31")
    assert empty.status_code == 200 and empty.content.startswith(b"%PDF")


def test_exports_respect_scope_and_filters(
    client: TestClient, auth: AuthFor, world: dict[str, Any], db: Session
) -> None:
    month_of_work(client, auth, world, db)
    # T21: the Meknès manager exports Meknès only.
    _, table = parse_csv(export(client, auth("manager"), "daily", "csv").content)
    assert {row[0] for row in table[1:]} == {"EMP-M"}
    _, table = parse_csv(
        export(client, auth("hr"), "daily", "csv", site_id=world["rabat"].id).content
    )
    assert {row[0] for row in table[1:]} == {"EMP-R"}
    meta, _ = parse_csv(
        export(client, auth("hr"), "daily", "csv", site_id=world["rabat"].id).content
    )
    assert ["# Filtres", "site Rabat"] in meta
    # Another company's admin sees nothing of company A.
    _, table = parse_csv(export(client, auth("admin_b"), "daily", "csv").content)
    assert table[1:] == []


def test_export_input_errors(client: TestClient, auth: AuthFor) -> None:
    r = client.get(f"{API}/exports/daily", headers=auth("hr"), params={"format": "csv"})
    assert r.status_code == 422 and r.json()["code"] == "PERIOD_REQUIRED"
    too_long = {
        "date_from": "2025-01-01",
        "date_to": (date(2025, 1, 1) + timedelta(days=400)).isoformat(),
    }
    r = client.get(f"{API}/exports/daily", headers=auth("hr"), params={"format": "csv", **too_long})
    assert r.status_code == 422
    r = client.get(f"{API}/exports/weekly", headers=auth("hr"), params={"format": "csv", **MAY})
    assert r.status_code == 422
    r = client.get(f"{API}/exports/daily", params={"format": "csv", **MAY})
    assert r.status_code == 401
