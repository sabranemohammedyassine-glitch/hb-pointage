"""Rule-set use cases (DE-API-04).

A rule set is never modified in place: every change inserts the next version of the
company's rule set, with its own premium categories, and makes it the company default.
Past attendance days keep pointing to the version they were computed with (FR-CAL-08).

A version may apply from a past date: the days from that date to today are then queued
for recalculation (FR-CAL-07), except those of locked months (FR-CAL-11).
"""

from datetime import date, datetime, time
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.db_errors import commit_or_conflict, flush_or_conflict
from app.core.deps import Principal
from app.core.errors import ApiError
from app.core.scope import get_visible, resolve_company_id
from app.core.timeutil import today_local
from app.modules.attendance import planner
from app.modules.audit import service as audit
from app.modules.org.models import Company
from app.modules.rules import schemas as s
from app.modules.rules.models import PremiumCategory, RuleSet

PARAM_FIELDS = tuple(s.RuleParams.model_fields)


def _company(db: Session, company_id: int) -> Company:
    company = db.get(Company, company_id)
    if company is None:
        raise ApiError(422, "INVALID_COMPANY", "Company not found")
    return company


def _next_version(db: Session, company_id: int) -> int:
    current = db.scalar(select(func.max(RuleSet.version)).where(RuleSet.company_id == company_id))
    return (current or 0) + 1


def categories_of(db: Session, rule_set_id: int) -> list[PremiumCategory]:
    stmt = select(PremiumCategory).where(PremiumCategory.rule_set_id == rule_set_id)
    return list(db.scalars(stmt.order_by(PremiumCategory.id)))


def _insert_version(
    db: Session,
    p: Principal,
    company: Company,
    params: dict[str, Any],
    categories: list[s.CategoryIn],
    reason: str | None,
    effective_from: date | None = None,
) -> RuleSet:
    rule_set = RuleSet(**params, company_id=company.id, version=_next_version(db, company.id))
    if effective_from is not None:
        rule_set.effective_from = datetime.combine(
            effective_from, time(0), tzinfo=ZoneInfo(company.timezone)
        )
    db.add(rule_set)
    flush_or_conflict(db)
    for cat in categories:
        db.add(PremiumCategory(**cat.model_dump(), rule_set_id=rule_set.id))
    company.default_rule_set_id = rule_set.id
    flush_or_conflict(db)
    audit.record(
        db,
        p,
        "rule_set",
        rule_set.id,
        "CREATE",
        new=audit.snapshot(rule_set)
        | {"categories": [c.model_dump(mode="json") for c in categories]},
        reason=reason,
        company_id=company.id,
    )
    today = today_local(company.timezone)
    planner.enqueue(
        db,
        planner.employees_of_company(company.id),
        min(effective_from or today, today),
        today,
        f"rule set v{rule_set.version}",
        horizon=False,
    )
    commit_or_conflict(db)
    db.refresh(rule_set)
    return rule_set


def create_rule_set(db: Session, p: Principal, body: s.RuleSetCreate) -> RuleSet:
    company = _company(db, resolve_company_id(p, body.company_id))
    params = body.model_dump(include=set(PARAM_FIELDS))
    return _insert_version(db, p, company, params, body.categories, None, body.effective_from)


def update_rule_set(db: Session, p: Principal, rule_set_id: int, body: s.RuleSetUpdate) -> RuleSet:
    base = get_visible(db, p, RuleSet, rule_set_id)
    changes = body.model_dump(exclude_unset=True, exclude={"categories", "effective_from"})
    params = {f: getattr(base, f) for f in PARAM_FIELDS} | changes
    categories = (
        body.categories
        if body.categories is not None
        else [
            s.CategoryIn.model_validate(c, from_attributes=True) for c in categories_of(db, base.id)
        ]
    )
    reason = f"New version from v{base.version}"
    company = _company(db, base.company_id)
    return _insert_version(db, p, company, params, categories, reason, body.effective_from)


def effective_rule_set(db: Session, company_id: int, at: datetime) -> RuleSet | None:
    """Version in force at `at`; before the first version, the first one applies."""
    stmt = select(RuleSet).where(RuleSet.company_id == company_id)
    in_force = db.scalar(
        stmt.where(RuleSet.effective_from <= at).order_by(RuleSet.version.desc()).limit(1)
    )
    return in_force or db.scalar(stmt.order_by(RuleSet.version).limit(1))


def to_out(db: Session, rule_set: RuleSet) -> s.RuleSetOut:
    out = s.RuleSetOut.model_validate(rule_set)
    company = db.get(Company, rule_set.company_id)
    out.current = company is not None and company.default_rule_set_id == rule_set.id
    out.categories = [s.CategoryOut.model_validate(c) for c in categories_of(db, rule_set.id)]
    return out
