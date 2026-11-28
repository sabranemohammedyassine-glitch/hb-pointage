"""Demo week for the video: Monday 23 – Saturday 28 November 2026.

Adds fictitious punches for the current week, so that the dashboard, the mobile history
and the attendance list show recent examples of each case handled by the engine. It reuses
the helpers of `seeds.seed_demo` (same punch shape, deterministic client UUIDs, so a re-run
adds nothing). Only punches before "now" are written; the open day of EMP-007 on Wednesday
is left for the real safety-close job of the worker.

Run after `seeds.seed_demo`, from the repository root:
    docker compose exec -T api python - < video_demo/tools/seed_week.py
"""

import random
from datetime import date, datetime, time, timedelta

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

import app.models  # noqa: F401
from app.core.config import get_settings
from app.modules.attendance import planner
from app.modules.attendance.service import drain
from app.modules.org.models import Company, Employee, Site
from seeds.seed_demo import TZ, Punches
from seeds.seed_min import COMPANY, START

MON, SAT = date(2026, 11, 23), date(2026, 11, 28)
NOW = datetime.now(TZ)


def jitter(rng: random.Random, hhmm: str, spread: int) -> str:
    t = datetime.combine(MON, time.fromisoformat(hhmm)) + timedelta(
        minutes=rng.randint(-spread, spread)
    )
    return t.strftime("%H:%M")


class PastOnly(Punches):
    """Skips any punch that would be in the future."""

    def add(self, matricule, site, kind, day, hhmm, *, next_day=False, **kw):  # type: ignore[override]
        at = datetime.combine(day + timedelta(days=1 if next_day else 0), time.fromisoformat(hhmm), TZ)
        if at < NOW:
            super().add(matricule, site, kind, day, hhmm, next_day=next_day, **kw)


SIEGE, CASA, DEPOT, SALE, MEKNES = (
    "Siège Rabat",
    "Agence Casablanca",
    "Dépôt Kénitra",
    "Chantier Salé",
    "Unité Meknès",
)

# (matricule, day) → punches (site, type, time, extra)
SCENARIOS: dict[tuple[str, date], list[tuple[str, str, str, dict]]] = {
    # Monday: a forgotten exit, older than the 3-day safety-close look-back → HR correction.
    ("EMP-002", date(2026, 11, 23)): [(CASA, "IN", "08:58", {})],
    # Monday: EMP-006 does not come → no punch at all (absence).
    ("EMP-006", date(2026, 11, 23)): [],
    # Tuesday: late arrival and overtime (same figures as the §8 reference case).
    ("EMP-009", date(2026, 11, 24)): [(SIEGE, "IN", "08:42", {}), (SIEGE, "OUT", "17:48", {})],
    # Tuesday: early departure.
    ("EMP-003", date(2026, 11, 24)): [(DEPOT, "IN", "07:28", {}), (DEPOT, "OUT", "14:50", {})],
    # Wednesday: open day, left for the worker's safety close.
    ("EMP-007", date(2026, 11, 25)): [(MEKNES, "IN", "08:57", {})],
    # Wednesday: long day on the construction site → overtime.
    ("EMP-004", date(2026, 11, 25)): [(SALE, "IN", "07:58", {}), (SALE, "OUT", "19:35", {})],
    # Thursday: entry 450 m away from the site centre → accepted with an anomaly.
    ("EMP-001", date(2026, 11, 26)): [
        (SIEGE, "IN", "08:27", {"offset_m": 450}),
        (SIEGE, "OUT", "16:33", {}),
    ],
    # Thursday: a few minutes late.
    ("EMP-002", date(2026, 11, 26)): [(CASA, "IN", "09:14", {}), (CASA, "OUT", "17:02", {})],
    # Friday: offline punches, sent two hours later.
    ("EMP-004", date(2026, 11, 27)): [
        (SALE, "IN", "07:56", {"offline": True}),
        (SALE, "OUT", "18:02", {"offline": True}),
    ],
    # Friday: late beyond the 10-minute tolerance.
    ("EMP-005", date(2026, 11, 27)): [(SIEGE, "IN", "08:47", {}), (SIEGE, "OUT", "16:34", {})],
}
for d in (date(2026, 11, 24), date(2026, 11, 25)):  # trainee without a schedule
    SCENARIOS[("EMP-011", d)] = [(MEKNES, "IN", "09:30", {}), (MEKNES, "OUT", "16:00", {})]

REGULAR = {
    "EMP-001": (SIEGE, "08:30", "16:30", range(1, 6)),
    "EMP-002": (CASA, "09:00", "17:00", range(1, 7)),
    "EMP-003": (DEPOT, "07:30", "15:30", range(1, 6)),
    "EMP-004": (SALE, "08:00", "18:00", range(1, 7)),
    "EMP-005": (SIEGE, "08:30", "16:30", range(1, 6)),
    "EMP-006": (DEPOT, "06:00", "14:00", range(1, 6)),
    "EMP-007": (MEKNES, "09:00", "17:00", range(1, 6)),
    "EMP-008": (MEKNES, "14:00", "22:00", range(1, 6)),
    "EMP-009": (SIEGE, "08:30", "16:30", range(1, 6)),
}


def main() -> None:
    settings = get_settings()
    engine = create_engine(settings.migrations_database_url or settings.database_url)
    rng = random.Random(1123)
    with Session(engine) as db:
        company = db.scalar(select(Company).where(Company.name == COMPANY))
        assert company is not None
        sites = {s.name: s for s in db.scalars(select(Site).where(Site.company_id == company.id))}
        employees = {
            e.matricule: e
            for e in db.scalars(select(Employee).where(Employee.company_id == company.id))
        }
        p = PastOnly(db, employees, sites)
        for (mat, day), punches in SCENARIOS.items():
            for site, kind, hhmm, extra in punches:
                p.add(mat, site, kind, day, hhmm, **extra)
        day = MON
        while day <= SAT:
            for mat, (site, start, end, weekdays) in REGULAR.items():
                if day.isoweekday() not in weekdays or (mat, day) in SCENARIOS:
                    continue
                p.add(mat, site, "IN", day, jitter(rng, start, 4))
                p.add(mat, site, "OUT", day, jitter(rng, end, 4))
            if (day - START).days % 7 < 6:  # guard: six nights on, one off
                p.add("EMP-010", "Résidence Al Andalous", "IN", day, jitter(rng, "21:55", 3))
                p.add(
                    "EMP-010", "Résidence Al Andalous", "OUT", day, jitter(rng, "06:05", 3),
                    next_day=True,
                )
            day += timedelta(days=1)
        db.flush()
        planner.enqueue(
            db, planner.employees_of_company(company.id), MON, SAT, "demo week", horizon=False
        )
        db.commit()
        done = 0
        while processed := drain(db):
            done += processed
    print(f"{p.added} punches added, {done} attendance days calculated ({MON} → {SAT}).")


main()
