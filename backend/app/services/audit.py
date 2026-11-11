"""Minimal, privacy-safe action log used by the administration console.

Only identifiers and short metadata are stored: never contract text, passwords,
tokens or model prompts.
"""

from fastapi import Request
from sqlalchemy.orm import Session

from app.models import AuditLog, User

MAX_DETAIL_KEYS = 12


def client_ip(request: Request | None) -> str:
    if request is None or request.client is None:
        return ""
    return (request.client.host or "")[:64]


def _clean(detail: dict | None) -> dict:
    cleaned: dict = {}
    for key, value in list((detail or {}).items())[:MAX_DETAIL_KEYS]:
        if isinstance(value, (str, int, float, bool)) or value is None:
            cleaned[str(key)] = value if not isinstance(value, str) else value[:200]
        elif isinstance(value, (list, tuple)):
            cleaned[str(key)] = [str(item)[:80] for item in list(value)[:20]]
    return cleaned


def record_audit(
    db: Session,
    actor: User | None,
    action: str,
    *,
    target_type: str = "",
    target_id: int | None = None,
    detail: dict | None = None,
    request: Request | None = None,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        actor_name=(actor.display_name or actor.username) if actor else "",
        actor_role=actor.role if actor else "",
        action=action,
        target_type=target_type,
        target_id=target_id,
        detail=_clean(detail),
        ip=client_ip(request),
    )
    db.add(entry)
    return entry
