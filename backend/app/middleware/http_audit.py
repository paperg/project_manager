"""Log every HTTP call under /api/v1 to audit_logs (including GETs and anonymous calls)."""

from __future__ import annotations

import logging

from starlette.requests import Request

from app.api.deps import try_user_from_request
from app.services.audit_log import record_audit_log

logger = logging.getLogger(__name__)


async def audit_http_middleware(request: Request, call_next):
    response = await call_next(request)
    try:
        if request.method == "OPTIONS":
            return response
        path = request.url.path
        if not path.startswith("/api/v1"):
            return response

        actor = await try_user_from_request(request)
        qs = request.url.query
        detail = f"{request.method} {path}"
        if qs:
            detail += f"?{qs[:500]}"
        detail += f" → {response.status_code}"
        await record_audit_log(
            actor,
            "api.request",
            detail[:2000],
            resource_type="http",
            resource_id=None,
        )
    except Exception:
        logger.exception("http audit middleware failed for %s", request.url.path)
    return response
