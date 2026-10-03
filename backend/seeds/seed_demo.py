"""Demo dataset (SRS §9, D5): six sites, ten employees, their schedules, the default rule
set, the 2026 holidays and one month of punches (August 2026) covering the §9.3 scenarios.
The attendance days are then calculated.

Idempotent: runs `seed_min` first, then only adds what is missing (punches have fixed
client UUIDs). All people are fictitious. Run with:
    docker compose exec api python -m seeds.seed_demo
"""

import os
import random
import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

import app.models  # noqa: F401  (registers every table for the ORM)
from app.core.config import get_settings
from app.core.security import hash_secret
from app.engine.geo import haversine_m
from app.modules.attendance import planner
from app.modules.attendance.service import drain
from app.modules.org.models import Assignment, Company, Employee, Site, Team, TeamMember
from app.modules.planning.models import (
    Holiday,
    Schedule,
    ScheduleAssignment,
    ScheduleDay,
)
from app.modules.punch.models import Punch
from app.modules.rules.models import PremiumCategory, RuleSet
from app.modules.rules.schemas import DEFAULT_CATEGORIES
from seeds.seed_min import COMPANY, START, _get_or_add
from seeds.seed_min import seed as seed_min

TZ = ZoneInfo("Africa/Casablanca")
SPRINT1_START = date(2026, 9, 1)
MONTH_START, MONTH_END = date(2026, 8, 1), date(2026, 8, 31)
NS = uuid.UUID("5b0c3f6e-2f55-4d1c-9a8e-6f1d2c3b4a59")  # demo punch UUID namespace
REFERENCE_DAY = date(2026, 8, 11)  # the §8 reference case (T13), a Tuesday

EXTRA_SITES = [
    dict(
        name="Agence Casablanca",
        city="Casablanca",
        site_type="AGENCY",
        lat=33.5731,
        lng=-7.5898,
        radius_m=100,
    ),
    dict(
        name="Dépôt Kénitra",
        city="Kénitra",
        site_type="DEPOT",
        lat=34.2610,
        lng=-6.5802,
        radius_m=150,
    ),
    dict(
        name="Chantier Salé",
        city="Salé",
        site_type="CONSTRUCTION_SITE",
        lat=34.0531,
        lng=-6.7985,
        radius_m=200,
    ),
]

# matricule, first name, last name, job, department, site
EXTRA_EMPLOYEES = [
    ("EMP-002", "Salma", "Bennani", "Chargée de clientèle", "Commercial", "Agence Casablanca"),
    ("EMP-003", "Mehdi", "Alaoui", "Magasinier", "Logistique", "Dépôt Kénitra"),
    ("EMP-004", "Yassine", "Tazi", "Chef de chantier", "Travaux", "Chantier Salé"),
    ("EMP-005", "Khadija", "Zahraoui", "Responsable RH", "RH", "Siège Rabat"),
    ("EMP-006", "Amine", "Berrada", "Cariste", "Logistique", "Dépôt Kénitra"),
    ("EMP-007", "Sara", "Lahlou", "Opératrice", "Opérations", "Unité Meknès"),
    ("EMP-009", "Youssef", "Idrissi", "Comptable", "Finance", "Siège Rabat"),
    # Not in SRS §9.2: a trainee without any schedule, for the T20 scenario.
    ("EMP-011", "Nadia", "Fassi", "Stagiaire", "Opérations", "Unité Meknès"),
]

# 2026 public holidays. Religious dates are estimates to be confirmed by an admin every
# year (SRS §10.4 point 5).
HOLIDAYS = [
    (date(2026, 1, 1), "Nouvel An"),
    (date(2026, 1, 11), "Manifeste de l'Indépendance"),
    (date(2026, 1, 14), "Nouvel An amazigh"),
    (date(2026, 3, 20), "Aïd al-Fitr (estimation)"),
    (date(2026, 3, 21), "Aïd al-Fitr (estimation)"),
    (date(2026, 5, 1), "Fête du Travail"),
    (date(2026, 5, 27), "Aïd al-Adha (estimation)"),
    (date(2026, 5, 28), "Aïd al-Adha (estimation)"),
    (date(2026, 6, 16), "1er Moharram (estimation)"),
    (date(2026, 7, 30), "Fête du Trône"),
    (date(2026, 8, 14), "Allégeance Oued Ed-Dahab"),
    (date(2026, 8, 20), "Révolution du Roi et du Peuple"),
    (date(2026, 8, 21), "Fête de la Jeunesse"),
    (date(2026, 8, 25), "Aïd al-Mawlid (estimation)"),
    (date(2026, 11, 6), "Marche Verte"),
    (date(2026, 11, 18), "Fête de l'Indépendance"),
]


def _day(start: str, end: str, brk: int = 30, **kw: object) -> dict[str, object]:
    return {
        "working": True,
        "start_time": time.fromisoformat(start),
        "end_time": time.fromisoformat(end),
        "break_minutes": brk,
        "tol_late_min": 10,
        "tol_early_min": 5,
        "ot_threshold_min": 15,  # a few minutes past the end are not overtime
        **kw,
    }


def _weekdays(start: str, end: str, brk: int = 30, days: range = range(1, 6)) -> dict[int, dict]:
    return {d: _day(start, end, brk) for d in days}


# name → (type, day grid keyed by weekday or rotation slot, rotation slots, slot days)
SCHEDULES: dict[str, tuple[str, dict[int, dict], int | None, int | None]] = {
    "Siège 08:30-16:30": ("SITE_DEFAULT", _weekdays("08:30", "16:30"), None, None),
    "Agence 09:00-17:00": (
        "SITE_DEFAULT",
        _weekdays("09:00", "17:00", days=range(1, 7)),
        None,
        None,
    ),
    "Dépôt 07:30-15:30": ("SITE_DEFAULT", _weekdays("07:30", "15:30"), None, None),
    "Chantier 08:00-18:00": (
        "SITE_DEFAULT",
        _weekdays("08:00", "18:00", brk=60, days=range(1, 7)),
        None,
        None,
    ),
    "Dépôt matin 06:00-14:00": ("FIXED", _weekdays("06:00", "14:00"), None, None),
    "Meknès matin 09:00-17:00": ("FIXED", _weekdays("09:00", "17:00"), None, None),
    "Meknès après-midi 14:00-22:00": ("FIXED", _weekdays("14:00", "22:00"), None, None),
    "Résidence 3x8": (
        "SHIFT",
        {0: _day("06:00", "14:00", 0), 1: _day("14:00", "22:00", 0), 2: _day("22:00", "06:00", 0)},
        3,
        7,
    ),
    # Guards: six nights on, one night off.
    "Gardiennage nuit 22:00-06:00": (
        "SHIFT",
        {i: (_day("22:00", "06:00", 0) if i < 6 else {"working": False}) for i in range(7)},
        7,
        1,
    ),
}


def _schedule(db: Session, company: Company, name: str) -> Schedule:
    stype, days, slots, slot_days = SCHEDULES[name]
    sch, new = _get_or_add(
        db,
        Schedule,
        {"company_id": company.id, "name": name},
        schedule_type=stype,
        rotation_slots=slots,
        rotation_slot_days=slot_days,
    )
    if new:
        for key, spec in days.items():
            slot = {"rotation_index": key} if stype == "SHIFT" else {"weekday": key}
            db.add(ScheduleDay(schedule_id=sch.id, **slot, **spec))
        db.flush()
    return sch


def _assign(db: Session, sch: Schedule, target_type: str, target_id: int) -> None:
    _get_or_add(
        db,
        ScheduleAssignment,
        {"schedule_id": sch.id, "target_type": target_type, "target_id": target_id},
        valid_from=START,
        rotation_anchor=START if sch.schedule_type == "SHIFT" else None,
    )


def _rule_set(db: Session, company: Company) -> RuleSet:
    rs = db.scalar(select(RuleSet).where(RuleSet.company_id == company.id).limit(1))
    if rs is None:
        # Two validation levels and manager corrections under HR confirmation, so that
        # the demo shows the whole FR-VAL workflow (the Meknès manager is level 1).
        rs = RuleSet(
            company_id=company.id,
            version=1,
            name="Règles par défaut",
            validation_levels=2,
            manager_can_correct=True,
        )
        # In force for the whole demo period.
        rs.effective_from = datetime(2026, 1, 1, tzinfo=UTC)
        db.add(rs)
        db.flush()
        for cat in DEFAULT_CATEGORIES:
            db.add(PremiumCategory(rule_set_id=rs.id, **cat.model_dump()))
    company.default_rule_set_id = company.default_rule_set_id or rs.id
    return rs


# --- Punches --------------------------------------------------------------------


class Punches:
    """Collects the month's punches; each gets a deterministic client UUID."""

    def __init__(self, db: Session, employees: dict[str, Employee], sites: dict[str, Site]):
        self.db, self.employees, self.sites = db, employees, sites
        self.added = 0

    def add(
        self,
        matricule: str,
        site: str,
        kind: str,
        day: date,
        hhmm: str,
        *,
        next_day: bool = False,
        source: str = "MANUAL",
        offset_m: float = 20.0,
        offline: bool = False,
    ) -> None:
        local = datetime.combine(
            day + timedelta(days=1 if next_day else 0), time.fromisoformat(hhmm), TZ
        )
        client_uuid = uuid.uuid5(NS, f"{matricule}|{local.isoformat()}|{kind}")
        if self.db.scalar(select(Punch.id).where(Punch.client_uuid == client_uuid)):
            return
        s = self.sites[site]
        lat = s.lat + offset_m / 111_320
        distance = haversine_m(s.lat, s.lng, lat, s.lng)
        out_of_zone = distance > s.radius_m
        at = local.astimezone(UTC)
        flags = "OUT_OF_ZONE" if out_of_zone else None
        if source == "AUTO_SAFETY_CLOSE":
            # As the safety-close job writes it: no position, sent to review (SDD §9.5).
            flags, lat, distance = "UNCLOSED,AUTO_EXIT_UNCERTAIN", None, None  # type: ignore[assignment]
        self.db.add(
            Punch(
                client_uuid=client_uuid,
                employee_id=self.employees[matricule].id,
                site_id=s.id,
                punch_type=kind,
                source=source,
                # Offline punches reach the server later; their event time was estimated
                # from the monotonic clock (BR-24).
                server_received_at=at + timedelta(hours=2) if offline else at,
                device_time=at + timedelta(seconds=40),
                event_time=at,
                lat=lat,
                lng=s.lng if lat is not None else None,
                accuracy_m=8.0 if lat is not None else None,
                distance_m=distance,
                status="ACCEPTED_WITH_ANOMALY" if flags else "ACCEPTED",
                anomaly_code=flags,
                offline=offline,
            )
        )
        self.added += 1


def _jitter(rng: random.Random, hhmm: str, spread: int) -> str:
    t = datetime.combine(MONTH_START, time.fromisoformat(hhmm)) + timedelta(
        minutes=rng.randint(-spread, spread)
    )
    return t.strftime("%H:%M")


def _scenarios(p: Punches) -> set[tuple[str, date]]:
    """SRS §9.3 scenarios; returns the (employee, day) pairs they replace."""
    salle, siege, depot = "Chantier Salé", "Siège Rabat", "Dépôt Kénitra"
    days: dict[tuple[str, date], list[tuple[str, str, str, dict[str, object]]]] = {
        # T13 reference case.
        ("EMP-009", REFERENCE_DAY): [(siege, "IN", "08:42", {}), (siege, "OUT", "17:48", {})],
        # Early departure.
        ("EMP-003", date(2026, 8, 6)): [(depot, "IN", "07:28", {}), (depot, "OUT", "14:50", {})],
        # Forgotten exit: the safety close generated the OUT at the planned end (FR-EXT-05).
        ("EMP-007", date(2026, 8, 13)): [
            ("Unité Meknès", "IN", "08:57", {}),
            ("Unité Meknès", "OUT", "17:00", {"source": "AUTO_SAFETY_CLOSE"}),
        ],
        # Forgotten exit found by HR (T17 in the demo): only the IN reached the server.
        ("EMP-002", date(2026, 8, 19)): [("Agence Casablanca", "IN", "08:58", {})],
        # Punch out of the geofence, accepted with an anomaly.
        ("EMP-001", date(2026, 8, 18)): [
            (siege, "IN", "08:27", {"offset_m": 450}),
            (siege, "OUT", "16:33", {}),
        ],
        # Work on a public holiday (T11): the depot opened for a delivery.
        ("EMP-003", date(2026, 8, 20)): [(depot, "IN", "09:00", {}), (depot, "OUT", "13:00", {})],
        # Offline punches, sent two hours later (FR-SYN).
        ("EMP-004", date(2026, 8, 24)): [
            (salle, "IN", "07:56", {"offline": True}),
            (salle, "OUT", "18:02", {"offline": True}),
        ],
    }
    for d in (date(2026, 8, 4), date(2026, 8, 12), date(2026, 8, 26)):  # a few minutes late
        days[("EMP-002", d)] = [
            ("Agence Casablanca", "IN", "09:14", {}),
            ("Agence Casablanca", "OUT", "17:02", {}),
        ]
    for d in (date(2026, 8, 5), date(2026, 8, 27)):  # hours after the end of the schedule
        days[("EMP-004", d)] = [(salle, "IN", "07:58", {}), (salle, "OUT", "19:35", {})]
    for d in (date(2026, 8, 10), date(2026, 8, 11)):  # employee without a schedule (T20)
        days[("EMP-011", d)] = [
            ("Unité Meknès", "IN", "09:30", {}),
            ("Unité Meknès", "OUT", "16:00", {}),
        ]
    for (mat, day), punches in days.items():
        for site, kind, hhmm, extra in punches:
            p.add(mat, site, kind, day, hhmm, **extra)  # type: ignore[arg-type]
    return set(days)


def _month_punches(p: Punches) -> None:
    rng = random.Random(2026)  # deterministic jitter
    holidays = {d for d, _ in HOLIDAYS}
    replaced = _scenarios(p)
    # matricule → site, start, end, working ISO weekdays
    regular = {
        "EMP-001": ("Siège Rabat", "08:30", "16:30", range(1, 6)),
        "EMP-002": ("Agence Casablanca", "09:00", "17:00", range(1, 7)),
        "EMP-003": ("Dépôt Kénitra", "07:30", "15:30", range(1, 6)),
        "EMP-004": ("Chantier Salé", "08:00", "18:00", range(1, 7)),
        "EMP-005": ("Siège Rabat", "08:30", "16:30", range(1, 6)),
        "EMP-006": ("Dépôt Kénitra", "06:00", "14:00", range(1, 6)),
        "EMP-007": ("Unité Meknès", "09:00", "17:00", range(1, 6)),
        "EMP-008": ("Unité Meknès", "14:00", "22:00", range(1, 6)),
        "EMP-009": ("Siège Rabat", "08:30", "16:30", range(1, 6)),
    }
    day = MONTH_START
    while day <= MONTH_END:
        for mat, (site, start, end, weekdays) in regular.items():
            if day.isoweekday() not in weekdays or day in holidays or (mat, day) in replaced:
                continue
            if mat == "EMP-003" and date(2026, 8, 17) <= day <= date(2026, 8, 19):
                site, start, end = "Chantier Salé", "08:00", "18:00"  # temporary posting
            p.add(mat, site, "IN", day, _jitter(rng, start, 4))
            p.add(mat, site, "OUT", day, _jitter(rng, end, 4))
        # EMP-010, guard: nights of 22:00-06:00, six on and one off (holidays included).
        if (day - START).days % 7 < 6:
            p.add("EMP-010", "Résidence Al Andalous", "IN", day, _jitter(rng, "21:55", 3))
            out = _jitter(rng, "06:05", 3)
            p.add("EMP-010", "Résidence Al Andalous", "OUT", day, out, next_day=True)
        day += timedelta(days=1)


def seed(db: Session, password: str, pin: str) -> list[str]:
    created = seed_min(db, password, pin)
    company = db.scalar(select(Company).where(Company.name == COMPANY))
    assert company is not None
    # Databases seeded in sprint 1 started on 1 September: move them to the demo start.
    for model in (Assignment, TeamMember):
        for row in db.scalars(select(model).where(model.valid_from == SPRINT1_START)):
            row.valid_from = START

    sites = {s.name: s for s in db.scalars(select(Site).where(Site.company_id == company.id))}
    for spec in EXTRA_SITES:
        values = {k: v for k, v in spec.items() if k != "name"}
        sites[spec["name"]], new = _get_or_add(
            db, Site, {"company_id": company.id, "name": spec["name"]}, **values
        )
        if new:
            created.append(f"site {spec['name']}")

    for mat, first, last, job, dept, site in EXTRA_EMPLOYEES:
        emp, new = _get_or_add(
            db,
            Employee,
            {"company_id": company.id, "matricule": mat},
            first_name=first,
            last_name=last,
            job_title=job,
            department=dept,
            hire_date=START,
            mobile_login=mat,
            pin_hash=hash_secret(pin),
        )
        if new:
            db.add(
                Assignment(
                    employee_id=emp.id, site_id=sites[site].id, kind="PRINCIPAL", valid_from=START
                )
            )
            created.append(f"employee {mat}")
    db.flush()
    employees = {
        e.matricule: e
        for e in db.scalars(select(Employee).where(Employee.company_id == company.id))
    }
    _get_or_add(
        db,
        Assignment,
        {
            "employee_id": employees["EMP-003"].id,
            "kind": "TEMPORARY",
            "valid_from": date(2026, 8, 17),
        },
        site_id=sites["Chantier Salé"].id,
        valid_to=date(2026, 8, 19),
    )

    _rule_set(db, company)
    for name, site in (
        ("Siège 08:30-16:30", "Siège Rabat"),
        ("Agence 09:00-17:00", "Agence Casablanca"),
        ("Dépôt 07:30-15:30", "Dépôt Kénitra"),
        ("Chantier 08:00-18:00", "Chantier Salé"),
    ):
        sites[site].default_schedule_id = _schedule(db, company, name).id
    _assign(db, _schedule(db, company, "Résidence 3x8"), "SITE", sites["Résidence Al Andalous"].id)
    _assign(
        db, _schedule(db, company, "Dépôt matin 06:00-14:00"), "EMPLOYEE", employees["EMP-006"].id
    )

    teams = {}
    for team_name, sched, members in (
        ("Équipe matin Meknès", "Meknès matin 09:00-17:00", ["EMP-007"]),
        ("Équipe après-midi Meknès", "Meknès après-midi 14:00-22:00", ["EMP-008"]),
    ):
        team, _ = _get_or_add(
            db,
            Team,
            {"company_id": company.id, "name": team_name},
            site_id=sites["Unité Meknès"].id,
        )
        teams[team_name] = team
        for mat in members:
            _get_or_add(
                db,
                TeamMember,
                {"team_id": team.id, "employee_id": employees[mat].id},
                valid_from=START,
            )
        _assign(db, _schedule(db, company, sched), "TEAM", team.id)
    night = db.scalar(
        select(Team).where(Team.company_id == company.id, Team.name == "Équipe nuit Andalous")
    )
    assert night is not None
    _assign(db, _schedule(db, company, "Gardiennage nuit 22:00-06:00"), "TEAM", night.id)

    for day, label in HOLIDAYS:
        _, new = _get_or_add(db, Holiday, {"company_id": company.id, "day": day}, label=label)
        if new:
            created.append(f"holiday {day}")

    punches = Punches(db, employees, sites)
    _month_punches(punches)
    if punches.added:
        created.append(f"{punches.added} punches")
    db.flush()
    queued = planner.enqueue(
        db,
        planner.employees_of_company(company.id),
        MONTH_START,
        MONTH_END,
        "demo seed",
        horizon=False,
    )
    db.commit()
    done = 0
    while processed := drain(db):
        done += processed
    if queued:
        created.append(f"{done} attendance days calculated")
    return created


def main() -> None:
    from sqlalchemy import create_engine

    settings = get_settings()
    engine = create_engine(settings.migrations_database_url or settings.database_url)
    password = os.environ.get("SEED_PASSWORD", "ChangeMe123!")
    pin = os.environ.get("SEED_PIN", "123456")
    with Session(engine) as db:
        created = seed(db, password, pin)
    print("Created:\n  " + "\n  ".join(created) if created else "Nothing to do.")
    print(f"Web logins use password {password!r}; mobile logins EMP-001…011 use PIN {pin!r}.")
    print(f"Reference case (T13): EMP-009 on {REFERENCE_DAY}.")


if __name__ == "__main__":
    main()
