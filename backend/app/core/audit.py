"""Immutable structured audit logging helper."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session


def record_audit(
    db: Session,
    *,
    actor_id: int | None,
    actor_role: str,
    action: str,
    resource_type: str,
    resource_id: str | int | None = None,
    details: dict[str, Any] | None = None,
) -> None:
    from app.models.entities import AuditLog

    entry = AuditLog(
        actor_id=actor_id,
        actor_role=actor_role,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        details=details or {},
    )
    db.add(entry)
    db.flush()
