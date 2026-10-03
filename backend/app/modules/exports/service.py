"""Daily and monthly exports (DE-API-09, FR-EXP-01…04).

Exports read the stored attendance days through the report filters and the caller's
scope (FR-EXP-02), carry their metadata (FR-EXP-04) and are audited.
"""

from collections import defaultdict
from datetime import date
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.deps import Principal
from app.core.errors import ApiError
from app.core.timeutil import utcnow
from app.modules.attendance.models import Anomaly
from app.modules.audit import service as audit
from app.modules.exports import render
from app.modules.exports.report import (
    DAILY_HEADER,
    Report,
    daily_rows,
    monthly_header,
    monthly_rows,
)
from app.modules.org.models import Company, Employee, Site, Team
from app.modules.reporting.filters import ReportFilters
from app.modules.reporting.service import load_days, now_local, premium_labels
from app.modules.rules.models import RuleSet

ReportKind = Literal["daily", "monthly"]
Format = Literal["csv", "xlsx", "pdf"]
MAX_ROWS = 20_000
TITLES = {"daily": "Rapport journalier de présence", "monthly": "Rapport mensuel de présence"}


def _fr(d: date) -> str:
    return d.strftime("%d/%m/%Y")


def _describe(db: Session, f: ReportFilters) -> str:
    parts: list[str] = []
    if f.site_id and (site := db.get(Site, f.site_id)):
        parts.append(f"site {site.name}")
    if f.team_id and (team := db.get(Team, f.team_id)):
        parts.append(f"équipe {team.name}")
    if f.department:
        parts.append(f"service {f.department}")
    if f.employee_id and (emp := db.get(Employee, f.employee_id)):
        parts.append(f"employé {emp.matricule}")
    return ", ".join(parts) or "aucun"


def build(db: Session, p: Principal, kind: ReportKind, f: ReportFilters) -> Report:
    date_from, date_to = f.period()
    days = load_days(db, p, f)
    if len(days) > MAX_ROWS:
        raise ApiError(422, "TOO_MANY_ROWS", "Narrow the filters", f"{len(days)} days selected")
    employees = {
        e.id: e
        for e in db.scalars(select(Employee).where(Employee.id.in_({d.employee_id for d in days})))
    }
    company_id = f.company_id or p.company_id
    company = db.get(Company, company_id) if company_id else None
    tz = company.timezone if company else get_settings().default_tz
    open_codes: dict[int, list[str]] = defaultdict(list)
    if days:
        for day_id, code in db.execute(
            select(Anomaly.attendance_day_id, Anomaly.code)
            .where(Anomaly.attendance_day_id.in_([d.id for d in days]), Anomaly.status == "OPEN")
            .order_by(Anomaly.id)
        ).tuples():
            open_codes[day_id].append(code)
    versions = sorted({d.rule_set_version for d in days if d.rule_set_version is not None})
    rule_sets = sorted(
        {d.rule_set_id for d in days if d.rule_set_id is not None}
        or (
            {r.id for r in db.scalars(select(RuleSet).where(RuleSet.company_id == company_id))}
            if company_id
            else set()
        )
    )
    meta = [
        ("Société", company.name if company else "Toutes"),
        ("Période", f"du {_fr(date_from)} au {_fr(date_to)}"),
        ("Généré le", now_local(tz).strftime("%d/%m/%Y %H:%M")),
        ("Par", p.full_name),
        ("Filtres", _describe(db, f)),
        ("Version(s) des règles", ", ".join(f"v{v}" for v in versions) or "—"),
    ]
    if kind == "daily":
        sites = dict(
            db.execute(select(Site.id, Site.name).where(Site.id.in_({d.site_id for d in days})))
            .tuples()
            .all()
        )
        header, rows = DAILY_HEADER, daily_rows(days, employees, sites, open_codes, tz)
    else:
        categories = list(premium_labels(db, rule_sets).values())
        counts = {day_id: len(codes) for day_id, codes in open_codes.items()}
        header = monthly_header(categories)
        rows = monthly_rows(days, employees, categories, counts)
    filename = f"presence_{kind}_{date_from.isoformat()}_{date_to.isoformat()}"
    return Report(TITLES[kind], meta, header, rows, filename)


def export(
    db: Session, p: Principal, kind: ReportKind, fmt: Format, f: ReportFilters
) -> tuple[bytes, str, str]:
    """Returns (content, media type, file name); records an audit entry."""
    report = build(db, p, kind, f)
    content = render.RENDERERS[fmt](report)
    audit.record(
        db,
        p,
        "export",
        None,
        "EXPORT",
        new={
            "report": kind,
            "format": fmt,
            "filters": f.as_dict(),
            "rows": len(report.rows),
            "at": utcnow().isoformat(),
        },
        company_id=f.company_id or p.company_id,
    )
    db.commit()
    return content, render.MEDIA_TYPES[fmt], f"{report.filename}.{fmt}"
