"""Audit logging helper service."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from app.models.audit_log import AuditLog
from app.models.user import User


def record_audit_log(
    db: Session,
    *,
    action: str,
    entity_type: str,
    entity_id: str,
    actor: Optional[User] = None,
    details: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Append an audit log entry to the current database transaction."""
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else None,
        actor_role=actor.role if actor else "ANONYMOUS",
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details,
    )
    db.add(entry)
    return entry
