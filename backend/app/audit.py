"""Audit log. Entries are written in the same transaction as the action they describe.

Never put names, email addresses, health details or chat text in `details`.
"""

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog, User
from app.rate_limit import client_ip


def record(
    db: Session,
    action: str,
    *,
    actor: User | None = None,
    actor_role: str | None = None,
    request: Request | None = None,
    target_type: str | None = None,
    target_id: int | str | None = None,
    **details,
) -> None:
    """Adds the entry. The caller commits."""
    role = actor_role or (actor.role if actor else "system")
    db.add(AuditLog(
        actor_id=actor.id if actor else None,
        actor_role=role,
        action=action,
        target_type=target_type,
        target_id=None if target_id is None else str(target_id),
        details=details,
        # Kept for staff only. Patients' addresses are not logged.
        ip=client_ip(request)[:45] if request and role == "admin" else None,
    ))
