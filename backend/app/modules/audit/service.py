"""Append-only audit writer (DE-API-10). Services call `record` for every sensitive change."""

from typing import Any

from fastapi.encoders import jsonable_encoder
from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.core.context import client_ip_var
from app.core.deps import Principal
from app.modules.audit.models import AuditLog

# Never copied into the audit trail.
SECRET_FIELDS = frozenset({"password_hash", "pin_hash", "token_hash"})


def snapshot(obj: Any) -> dict[str, Any]:
    """Column values of an ORM object, JSON-safe, without secrets or timestamps."""
    mapper = inspect(obj).mapper
    data = {
        attr.key: getattr(obj, attr.key)
        for attr in mapper.column_attrs
        if attr.key not in SECRET_FIELDS and attr.key not in ("created_at", "updated_at")
    }
    encoded: dict[str, Any] = jsonable_encoder(data)
    return encoded


def record(
    db: Session,
    principal: Principal | None,
    entity: str,
    entity_id: int | None,
    action: str,
    old: dict[str, Any] | None = None,
    new: dict[str, Any] | None = None,
    reason: str | None = None,
    company_id: int | None = None,
) -> None:
    """Adds an audit row to the current transaction (committed with the change itself)."""
    if old is not None and new is not None:
        changed = {k for k in new if old.get(k) != new.get(k)}
        old = {k: old.get(k) for k in changed}
        new = {k: new[k] for k in changed}
    db.add(
        AuditLog(
            company_id=company_id
            if company_id is not None
            else (principal and principal.company_id),
            user_id=principal.id if principal and principal.kind == "user" else None,
            entity=entity,
            entity_id=entity_id,
            action=action,
            old_value=old,
            new_value=new,
            reason=reason,
            ip=client_ip_var.get(),
        )
    )
