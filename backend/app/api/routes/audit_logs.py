from fastapi import APIRouter, Depends, Query

from app.api.deps import enforce_data_deletes_allowed, require_admin
from app.db.mongodb import get_database
from app.schemas.audit import AuditLogListResponse, AuditLogOut
from app.schemas.user import UserPublic

router = APIRouter(prefix="/audit-logs", tags=["audit-logs"])


def _to_audit_out(doc: dict) -> AuditLogOut:
    return AuditLogOut(
        id=str(doc.get("_id", "")),
        created_at=doc.get("created_at"),
        actor_id=str(doc.get("actor_id", "")),
        actor_username=str(doc.get("actor_username", "")),
        actor_full_name=str(doc.get("actor_full_name", "")),
        actor_role=str(doc.get("actor_role", "")),
        action=str(doc.get("action", "")),
        detail=str(doc.get("detail", "")),
        resource_type=doc.get("resource_type"),
        resource_id=doc.get("resource_id"),
    )


@router.get("", response_model=AuditLogListResponse)
async def list_audit_logs(
    _: UserPublic = Depends(require_admin),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=1, le=200),
) -> AuditLogListResponse:
    db = get_database()
    skip = (page - 1) * page_size
    total = await db.audit_logs.count_documents({})
    cursor = db.audit_logs.find({}).sort("created_at", -1).skip(skip).limit(page_size)
    docs = await cursor.to_list(length=page_size)
    return AuditLogListResponse(total=total, items=[_to_audit_out(d) for d in docs])


@router.delete("")
async def clear_audit_logs(_: UserPublic = Depends(require_admin)) -> dict:
    """Remove all audit log entries (admin only)."""
    enforce_data_deletes_allowed()
    db = get_database()
    result = await db.audit_logs.delete_many({})
    return {"deleted_count": result.deleted_count}
