"""Persist user action audit entries to MongoDB (best-effort, never raises to callers)."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from secrets import token_hex

from app.db.mongodb import get_database
from app.schemas.common import UserRole
from app.schemas.user import UserPublic

logger = logging.getLogger(__name__)


async def record_audit_log(
    actor: UserPublic | None,
    action: str,
    detail: str,
    *,
    resource_type: str | None = None,
    resource_id: str | None = None,
) -> None:
    """Insert one audit row. Swallows errors so business requests are not affected."""
    try:
        db = get_database()
        now = datetime.now(timezone.utc)
        if actor is None:
            aid = "anonymous"
            uname = "-"
            fname = "-"
            role_s = "anonymous"
        else:
            aid = actor.id
            uname = actor.username
            fname = actor.full_name
            role_s = actor.role.value if isinstance(actor.role, UserRole) else str(actor.role or "")
        doc = {
            "_id": f"log_{int(now.timestamp() * 1000)}_{token_hex(4)}",
            "created_at": now,
            "actor_id": aid,
            "actor_username": uname,
            "actor_full_name": fname,
            "actor_role": role_s,
            "action": action,
            "detail": detail[:2000] if detail else "",
            "resource_type": resource_type,
            "resource_id": resource_id,
        }
        await db.audit_logs.insert_one(doc)
    except Exception:
        logger.exception("audit_logs insert failed action=%s", action)
