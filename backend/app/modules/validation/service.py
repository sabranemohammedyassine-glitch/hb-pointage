"""Overtime validation workflow (DE-API-08, FR-VAL-01…05/07, SDD §7.6, §8.3).

Level 1 is the Manager (only when the rule set asks for two levels); level 2 is HR, whose
decision is final. The final decision sets the retained overtime, spreads it over the
candidate categories, and makes the day VALID. A recalculation that changes the
candidate restarts the workflow (attendance service); earlier decisions stay for audit.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import ADMINS, HR, Principal
from app.core.errors import ApiError, conflict, forbidden
from app.engine.categorizer import scale_categories
from app.modules.anomalies.service import ensure_open, rule_set_of
from app.modules.attendance.models import AttendanceDay, OtValidation
from app.modules.audit import service as audit
from app.modules.org.models import Employee
from app.modules.validation.schemas import OtDecisionIn

OPEN_STATUSES = ("PENDING", "MANAGER_APPROVED", "MANAGER_REJECTED")


def level_of(p: Principal) -> int:
    if p.has(*ADMINS, HR):
        return 2
    if p.manager_scoped:
        return 1
    raise forbidden("Only Managers and HR validate overtime")


def last_decision(db: Session, day: AttendanceDay, level: int) -> OtValidation | None:
    return db.scalar(
        select(OtValidation)
        .where(
            OtValidation.attendance_day_id == day.id,
            OtValidation.level == level,
            OtValidation.candidate_min == day.ot_candidate_min,
        )
        .order_by(OtValidation.id.desc())
        .limit(1)
    )


def _minutes(body: OtDecisionIn, candidate: int, default: int) -> int:
    if body.decision == "REJECT":
        return 0
    if body.decision == "APPROVE":
        return default
    if body.minutes is None:
        raise ApiError(422, "MINUTES_REQUIRED", "Give the retained minutes to adjust")
    if body.minutes > candidate:
        raise ApiError(
            422, "MINUTES_ABOVE_CANDIDATE", f"At most {candidate} minutes can be retained"
        )
    return body.minutes


def decide(db: Session, p: Principal, day: AttendanceDay, body: OtDecisionIn) -> OtValidation:
    ensure_open(day)
    if day.validation_status not in OPEN_STATUSES or day.status != "PENDING_VALIDATION":
        raise conflict("NOTHING_TO_VALIDATE", "This day has no overtime waiting for a decision")
    employee = db.get(Employee, day.employee_id)
    assert employee is not None
    rules = rule_set_of(db, day, employee)
    levels = rules.validation_levels if rules else 1
    level = level_of(p)
    candidate = day.ot_candidate_min
    needs_comment = body.decision in ("ADJUST", "REJECT")

    if level == 1:
        if levels == 1:
            raise conflict("SINGLE_LEVEL", "Overtime is validated by HR only under this rule set")
        if day.validation_status != "PENDING":
            raise conflict("ALREADY_DECIDED", "The manager decision is already taken")
        minutes = _minutes(body, candidate, candidate)
        new_status = "MANAGER_REJECTED" if body.decision == "REJECT" else "MANAGER_APPROVED"
    else:
        manager = last_decision(db, day, 1) if levels == 2 else None
        default = manager.minutes if manager and manager.decision != "REJECT" else candidate
        minutes = _minutes(body, candidate, default)
        if levels == 2:
            # HR overrides when it skips the Manager or does not follow its decision.
            follows = (
                manager is not None
                and (manager.decision == "REJECT") == (body.decision == "REJECT")
                and minutes == manager.minutes
            )
            needs_comment = needs_comment or not follows
        new_status = "REJECTED" if body.decision == "REJECT" else "APPROVED"
    if needs_comment and not body.comment:
        raise ApiError(
            422, "COMMENT_REQUIRED", "A comment is required to adjust, reject or override"
        )

    old = {
        "validation_status": day.validation_status,
        "ot_retained_min": day.ot_retained_min,
        "status": day.status,
    }
    v = OtValidation(
        attendance_day_id=day.id,
        level=level,
        decision=body.decision,
        minutes=minutes,
        candidate_min=candidate,
        comment=body.comment,
        user_id=p.id,
    )
    db.add(v)
    day.validation_status = new_status
    if level == 2:
        day.ot_retained_min = minutes
        day.ot_retained_by_category = scale_categories(day.ot_by_category, minutes)
        day.status = "VALID"
    db.flush()
    audit.record(
        db,
        p,
        "attendance_day",
        day.id,
        f"OT_VALIDATION_L{level}",
        old=old,
        new={
            "validation_status": day.validation_status,
            "ot_retained_min": day.ot_retained_min,
            "status": day.status,
            "decision": body.decision,
            "minutes": minutes,
            "candidate_min": candidate,
        },
        reason=body.comment,
        company_id=employee.company_id,
    )
    return v
