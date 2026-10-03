"""Rule-set endpoints (DE-API-04). Admins write; HR and Managers may read (SRS §10.1)."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import ADMINS, STAFF, Principal, require_roles
from app.core.pagination import Page, PageParams, page_params, paginate
from app.core.scope import get_visible, scope_filter
from app.modules.org.models import Company
from app.modules.rules import schemas as s
from app.modules.rules import service
from app.modules.rules.models import RuleSet

router = APIRouter(tags=["rule-sets"])

read = require_roles(*STAFF)
admin = require_roles(*ADMINS)


@router.get("/rule-sets", response_model=Page[s.RuleSetOut])
def list_rule_sets(
    company_id: int | None = None,
    current: bool | None = None,
    pg: PageParams = Depends(page_params),
    p: Principal = Depends(read),
    db: Session = Depends(get_db),
) -> Page[s.RuleSetOut]:
    stmt = scope_filter(select(RuleSet), p, RuleSet)
    if company_id is not None:
        stmt = stmt.where(RuleSet.company_id == company_id)
    if current:
        stmt = stmt.join(Company, Company.default_rule_set_id == RuleSet.id)
    stmt = stmt.order_by(RuleSet.company_id, RuleSet.version.desc())
    rows, total = paginate(db, stmt, pg)
    return Page(items=[service.to_out(db, r) for r in rows], total=total, **pg.model_dump())


@router.post("/rule-sets", response_model=s.RuleSetOut, status_code=status.HTTP_201_CREATED)
def create_rule_set(
    body: s.RuleSetCreate, p: Principal = Depends(admin), db: Session = Depends(get_db)
) -> s.RuleSetOut:
    return service.to_out(db, service.create_rule_set(db, p, body))


@router.get("/rule-sets/{rule_set_id}", response_model=s.RuleSetOut)
def get_rule_set(
    rule_set_id: int, p: Principal = Depends(read), db: Session = Depends(get_db)
) -> s.RuleSetOut:
    return service.to_out(db, get_visible(db, p, RuleSet, rule_set_id))


@router.patch("/rule-sets/{rule_set_id}", response_model=s.RuleSetOut)
def update_rule_set(
    rule_set_id: int,
    body: s.RuleSetUpdate,
    p: Principal = Depends(admin),
    db: Session = Depends(get_db),
) -> s.RuleSetOut:
    """Stores the change as the next version and makes it the company default."""
    return service.to_out(db, service.update_rule_set(db, p, rule_set_id, body))
