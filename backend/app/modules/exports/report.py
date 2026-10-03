"""Report content (FR-EXP-01/03/04), independent of the file format.

A report is a title, a metadata block (generation time, user, filters, rule-set
versions), a header and rows. Durations are `Minutes` so that each renderer can show
them in its own way (h:mm text, or a real duration in Excel).
"""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.modules.attendance.models import AttendanceDay
from app.modules.org.models import Employee
from app.modules.reporting.schemas import CategoryInfo
from app.modules.reporting.service import RETAINED, retained_min


class Minutes(int):
    """A duration in minutes."""


Cell = str | int | Minutes | date | None

STATUS_LABELS = {
    "SCHEDULED": "Prévu",
    "PRESENT": "Présent",
    "ABSENT": "Absent",
    "EXCUSED": "Absence justifiée",
    "OFF": "Repos",
    "CLOSED": "Clôturé",
    "TO_REVIEW": "À vérifier",
    "VALID": "Valide",
    "PENDING_VALIDATION": "HS à valider",
    "LOCKED": "Verrouillé",
}

DAILY_HEADER = [
    "Matricule",
    "Employé",
    "Date",
    "Site",
    "Entrée prévue",
    "Entrée réelle",
    "Sortie prévue",
    "Sortie réelle",
    "Retard",
    "Départ anticipé",
    "Brut",
    "Pause",
    "Net",
    "Normal",
    "Surplus",
    "HS retenues",
    "Statut",
    "Anomalies",
]


@dataclass
class Report:
    title: str
    meta: list[tuple[str, str]]
    header: list[str]
    rows: list[list[Cell]] = field(default_factory=list)
    # Columns holding durations: totalled on the last row by renderers that show totals.
    filename: str = "export"


def hhmm(minutes: int) -> str:
    sign = "-" if minutes < 0 else ""
    minutes = abs(minutes)
    return f"{sign}{minutes // 60}:{minutes % 60:02d}"


def _time(value: datetime | None, tz: str) -> str:
    return value.astimezone(ZoneInfo(tz)).strftime("%H:%M") if value else ""


def _name(emp: Employee) -> str:
    return f"{emp.last_name} {emp.first_name}"


def daily_rows(
    days: Sequence[AttendanceDay],
    employees: dict[int, Employee],
    sites: dict[int, str],
    open_codes: dict[int, list[str]],
    tz: str,
) -> list[list[Cell]]:
    """One row per employee-day with the SRS §4.13 columns."""
    rows: list[list[Cell]] = []
    for d in days:
        emp = employees[d.employee_id]
        rows.append(
            [
                emp.matricule,
                _name(emp),
                d.work_date,
                sites.get(d.site_id, "") if d.site_id else "",
                _time(d.expected_in, tz),
                _time(d.actual_in, tz),
                _time(d.expected_out, tz),
                _time(d.actual_out, tz),
                Minutes(d.late_retained_min),
                Minutes(d.early_retained_min),
                Minutes(d.gross_min),
                Minutes(d.break_min),
                Minutes(d.net_min),
                Minutes(d.normal_min),
                Minutes(d.surplus_net_min),
                Minutes(retained_min(d)),
                STATUS_LABELS.get(d.status, d.status),
                ", ".join(open_codes.get(d.id, [])),
            ]
        )
    return rows


def monthly_header(categories: Sequence[CategoryInfo]) -> list[str]:
    return [
        "Matricule",
        "Employé",
        "Mois",
        "Jours travaillés",
        "Absences",
        "Absences justifiées",
        "Heures normales",
        "HS candidates",
        "HS retenues",
        *[f"{c.label} (+{c.premium_pct.normalize():f} %)" for c in categories],
        "Retard",
        "Départs anticipés",
        "Anomalies non résolues",
    ]


def monthly_rows(
    days: Sequence[AttendanceDay],
    employees: dict[int, Employee],
    categories: Sequence[CategoryInfo],
    open_counts: dict[int, int],
) -> list[list[Cell]]:
    """One row per employee and month (FR-EXP-03). Retained overtime counts only
    automatic or approved overtime (FR-VAL-05)."""
    groups: dict[tuple[int, str], list[AttendanceDay]] = defaultdict(list)
    for d in days:
        groups[(d.employee_id, d.work_date.strftime("%Y-%m"))].append(d)
    ordered = sorted(groups, key=lambda k: (employees[k[0]].matricule, k[1]))
    rows: list[list[Cell]] = []
    for emp_id, month in ordered:
        ds = groups[(emp_id, month)]
        emp = employees[emp_id]
        by_cat: dict[str, int] = defaultdict(int)
        for d in ds:
            if d.validation_status in RETAINED or d.validation_status is None:
                for code, minutes in (d.ot_retained_by_category or {}).items():
                    by_cat[code] += minutes
        rows.append(
            [
                emp.matricule,
                _name(emp),
                month,
                sum(1 for d in ds if d.gross_min > 0),
                sum(1 for d in ds if d.status == "ABSENT"),
                sum(1 for d in ds if d.status == "EXCUSED"),
                Minutes(sum(d.normal_min for d in ds)),
                Minutes(sum(d.ot_candidate_min for d in ds)),
                Minutes(sum(retained_min(d) for d in ds)),
                *[Minutes(by_cat.get(c.code, 0)) for c in categories],
                Minutes(sum(d.late_retained_min for d in ds)),
                Minutes(sum(d.early_retained_min for d in ds)),
                sum(open_counts.get(d.id, 0) for d in ds),
            ]
        )
    return rows
