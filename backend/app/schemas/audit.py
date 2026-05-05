from datetime import datetime

from pydantic import BaseModel


class AuditLogOut(BaseModel):
    id: str
    created_at: datetime
    actor_id: str
    actor_username: str
    actor_full_name: str
    actor_role: str
    action: str
    detail: str
    resource_type: str | None = None
    resource_id: str | None = None


class AuditLogListResponse(BaseModel):
    total: int
    items: list[AuditLogOut]
