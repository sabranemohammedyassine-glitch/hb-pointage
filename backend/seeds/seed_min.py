"""Minimal sprint 1 seed (D4 first delivery): accounts, 3 sites, 3 employees.

Idempotent: re-running updates nothing that already exists. All people are fictitious
(SRS §9). Run with:  docker compose exec api python -m seeds.seed_min
"""

import os
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_secret
from app.modules.org.models import (
    AppUser,
    Assignment,
    Company,
    Employee,
    Site,
    Team,
    TeamMember,
    UserScope,
)

COMPANY = "H-B PREMIUM COPRO"
START = date(2026, 8, 1)  # the demo month (seed_demo) starts here

# Approximate public coordinates; replace with the GPS points supplied by H-B (A5).
SITES = [
    dict(
        name="Siège Rabat",
        city="Rabat",
        site_type="HEAD_OFFICE",
        lat=34.020882,
        lng=-6.841650,
        radius_m=100,
        address="Avenue Mohammed V, Rabat",
    ),
    dict(
        name="Unité Meknès",
        city="Meknès",
        site_type="OPERATIONAL_UNIT",
        lat=33.895000,
        lng=-5.554700,
        radius_m=150,
    ),
    dict(
        name="Résidence Al Andalous",
        city="Rabat",
        site_type="RESIDENCE",
        lat=33.991300,
        lng=-6.849600,
        radius_m=80,
    ),
]

EMPLOYEES = [
    dict(
        matricule="EMP-001",
        first_name="Hassan",
        last_name="El Amrani",
        job_title="Technicien",
        department="Maintenance",
        site="Siège Rabat",
        mobile_login="EMP-001",
    ),
    dict(
        matricule="EMP-008",
        first_name="Omar",
        last_name="Chraibi",
        job_title="Superviseur",
        department="Opérations",
        site="Unité Meknès",
        mobile_login="EMP-008",
    ),
    dict(
        matricule="EMP-010",
        first_name="Karim",
        last_name="Ouazzani",
        job_title="Agent de sécurité",
        department="Sécurité",
        site="Résidence Al Andalous",
        mobile_login="EMP-010",
    ),
]


def _get_or_add[T](db: Session, model: type[T], lookup: dict, **values) -> tuple[T, bool]:
    obj = db.scalar(select(model).filter_by(**lookup))
    if obj is not None:
        return obj, False
    obj = model(**lookup, **values)
    db.add(obj)
    db.flush()
    return obj, True


def seed(db: Session, password: str, pin: str) -> list[str]:
    created: list[str] = []
    pwd = hash_secret(password)

    _, new = _get_or_add(
        db,
        AppUser,
        {"email": "superadmin@pointage.example"},
        full_name="Super Admin",
        password_hash=pwd,
        roles=["SUPER_ADMIN"],
    )
    if new:
        created.append("user superadmin@pointage.example")

    company, new = _get_or_add(db, Company, {"name": COMPANY}, timezone="Africa/Casablanca")
    if new:
        created.append(f"company {COMPANY}")

    sites: dict[str, Site] = {}
    for spec in SITES:
        values = {k: v for k, v in spec.items() if k != "name"}
        sites[spec["name"]], new = _get_or_add(
            db, Site, {"company_id": company.id, "name": spec["name"]}, **values
        )
        if new:
            created.append(f"site {spec['name']}")

    employees: dict[str, Employee] = {}
    for spec in EMPLOYEES:
        emp, new = _get_or_add(
            db,
            Employee,
            {"company_id": company.id, "matricule": spec["matricule"]},
            first_name=spec["first_name"],
            last_name=spec["last_name"],
            job_title=spec["job_title"],
            department=spec["department"],
            hire_date=START,
            mobile_login=spec["mobile_login"],
            pin_hash=hash_secret(pin),
        )
        employees[spec["matricule"]] = emp
        if new:
            db.add(
                Assignment(
                    employee_id=emp.id,
                    site_id=sites[spec["site"]].id,
                    kind="PRINCIPAL",
                    valid_from=START,
                )
            )
            created.append(f"employee {spec['matricule']}")

    team, new = _get_or_add(
        db,
        Team,
        {"company_id": company.id, "name": "Équipe nuit Andalous"},
        site_id=sites["Résidence Al Andalous"].id,
    )
    if new:
        db.add(TeamMember(team_id=team.id, employee_id=employees["EMP-010"].id, valid_from=START))
        created.append("team Équipe nuit Andalous")

    staff = [
        ("admin@hb.example", "Admin H-B", ["COMPANY_ADMIN"], None),
        ("rh@hb.example", "Khadija Zahraoui", ["HR"], None),
        ("manager.meknes@hb.example", "Omar Chraibi", ["MANAGER"], employees["EMP-008"].id),
    ]
    for email, name, roles, emp_id in staff:
        user, new = _get_or_add(
            db,
            AppUser,
            {"email": email},
            company_id=company.id,
            full_name=name,
            password_hash=pwd,
            roles=roles,
            employee_id=emp_id,
        )
        if new:
            created.append(f"user {email}")
            if "MANAGER" in roles:
                db.add(
                    UserScope(user_id=user.id, scope_type="SITE", scope_id=sites["Unité Meknès"].id)
                )
    db.commit()
    return created


def main() -> None:
    from sqlalchemy import create_engine

    settings = get_settings()
    # Seeding runs as the schema owner when available (same as migrations).
    engine = create_engine(settings.migrations_database_url or settings.database_url)
    password = os.environ.get("SEED_PASSWORD", "ChangeMe123!")
    pin = os.environ.get("SEED_PIN", "123456")
    with Session(engine) as db:
        created = seed(db, password, pin)
    if created:
        print("Created:\n  " + "\n  ".join(created))
    else:
        print("Nothing to do: seed data already present.")
    print(f"Web logins use password {password!r}; mobile logins EMP-001/008/010 use PIN {pin!r}.")


if __name__ == "__main__":
    main()
