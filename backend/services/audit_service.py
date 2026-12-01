"""Writes rows to the audit log: a permanent record of who changed what."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from models import AuditLog


def record_audit(
    session: Session,
    actor_id: int | None,
    action: str,
    entity_type: str,
    entity_id: int | None,
    details: dict[str, Any] | None = None,
) -> AuditLog:
    """Add an audit log row to the session. The caller commits it with its own change.

    Args:
        actor_id: the user who did it, or None for a system action.
        action: short dotted name, for example ``user.update`` or ``event.cancel``.
        entity_type: what kind of row changed, for example ``user``.
        entity_id: id of the row that changed.
        details: JSON-ready extra data, such as the old and new values.
    """
    entry = AuditLog(
        user_id=actor_id,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        details=details or {},
    )
    session.add(entry)
    return entry
