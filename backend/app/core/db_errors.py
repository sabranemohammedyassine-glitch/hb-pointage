"""Maps database constraint violations to 409 problem responses."""

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ApiError

CONSTRAINT_CODES: dict[str, tuple[str, str]] = {
    "uq_employee_matricule": ("MATRICULE_TAKEN", "Matricule already used in this company"),
    "uq_employee_mobile_login": ("MOBILE_LOGIN_TAKEN", "Mobile login already used"),
    "uq_app_user_email": ("EMAIL_TAKEN", "Email already used"),
    "ex_assignment_principal_overlap": (
        "ASSIGNMENT_OVERLAP",
        "Principal assignment overlaps an existing one",
    ),
    "ex_team_member_overlap": ("MEMBERSHIP_OVERLAP", "Membership overlaps an existing one"),
    "uq_user_scope": ("SCOPE_DUPLICATE", "Scope already assigned"),
    "uq_rule_set_version": ("RULE_SET_VERSION_TAKEN", "Rule set version already exists"),
    "uq_premium_category_code": ("CATEGORY_CODE_TAKEN", "Category code already used"),
    "uq_premium_category_kind_band": (
        "CATEGORY_DUPLICATE",
        "A category already covers this day kind and band",
    ),
    "uq_schedule_day_weekday": ("SCHEDULE_DAY_DUPLICATE", "Weekday defined twice"),
    "uq_schedule_day_rotation": ("SCHEDULE_DAY_DUPLICATE", "Rotation slot defined twice"),
    "ex_schedule_assignment_overlap": (
        "SCHEDULE_ASSIGNMENT_OVERLAP",
        "Schedule assignment overlaps an existing one",
    ),
    "ex_schedule_exception_day": ("EXCEPTION_DUPLICATE", "An exception already exists that day"),
    "ex_absence_overlap": ("ABSENCE_OVERLAP", "Absence overlaps an existing one"),
    "uq_holiday_day": ("HOLIDAY_DUPLICATE", "A holiday already exists that day"),
}


def constraint_name(exc: IntegrityError) -> str | None:
    diag = getattr(exc.orig, "diag", None)
    return getattr(diag, "constraint_name", None)


def _raise_conflict(db: Session, exc: IntegrityError) -> None:
    db.rollback()
    name = constraint_name(exc)
    if name in CONSTRAINT_CODES:
        code, title = CONSTRAINT_CODES[name]
        raise ApiError(409, code, title) from exc
    if name and name.startswith("fk_"):
        raise ApiError(409, "REFERENCED", "Referenced by other records", name) from exc
    raise exc


def commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError as exc:
        _raise_conflict(db, exc)


def flush_or_conflict(db: Session) -> None:
    """Flush early (e.g. to get an id before auditing), mapping violations to 409."""
    try:
        db.flush()
    except IntegrityError as exc:
        _raise_conflict(db, exc)
