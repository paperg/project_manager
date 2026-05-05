from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import enforce_data_deletes_allowed, get_current_user, require_admin
from app.db.mongodb import get_database
from app.schemas.common import UserRole
from app.schemas.project import ProjectCreate, ProjectOut
from app.schemas.user import UserPublic
from app.services.audit_log import record_audit_log
router = APIRouter(prefix="/projects", tags=["projects"])


def _as_project_out(doc: dict) -> ProjectOut:
    now = datetime.now(timezone.utc)
    return ProjectOut(
        id=str(doc.get("_id")),
        name=doc.get("name", ""),
        description=doc.get("description", ""),
        manager_id=doc.get("manager_id", ""),
        manager_name=doc.get("manager_name", ""),
        member_ids=doc.get("member_ids", []),
        member_names=doc.get("member_names", []),
        created_at=doc.get("created_at", now),
        updated_at=doc.get("updated_at", now),
    )


@router.get("", response_model=list[ProjectOut])
async def list_projects(user: UserPublic = Depends(get_current_user)) -> list[ProjectOut]:
    db = get_database()
    if user.role == UserRole.ADMIN:
        query: dict = {}
    elif user.role == UserRole.PROJECT_MANAGER:
        query = {"manager_id": user.id}
    else:
        # Members may browse all projects to join; task data remains scoped to joined projects only.
        query = {}
    docs = await db.projects.find(query).sort("updated_at", -1).to_list(length=2000)
    return [_as_project_out(item) for item in docs]


@router.post("", response_model=ProjectOut)
async def create_project(payload: ProjectCreate, admin: UserPublic = Depends(require_admin)) -> ProjectOut:
    db = get_database()
    manager = await db.users.find_one({"_id": payload.manager_id})
    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")
    now = datetime.now(timezone.utc)
    project_doc = {
        "_id": f"proj_{int(now.timestamp() * 1000)}",
        "name": payload.name,
        "description": payload.description,
        "manager_id": payload.manager_id,
        "manager_name": manager["full_name"],
        "member_ids": [payload.manager_id],
        "member_names": [manager["full_name"]],
        "created_at": now,
        "updated_at": now,
    }
    await db.projects.insert_one(project_doc)
    await db.users.update_one({"_id": payload.manager_id}, {"$set": {"role": UserRole.PROJECT_MANAGER}})
    await record_audit_log(
        admin,
        "project.create",
        f"Created project name={payload.name} manager_id={payload.manager_id}",
        resource_type="project",
        resource_id=project_doc["_id"],
    )
    return _as_project_out(project_doc)


@router.put("/{project_id}", response_model=ProjectOut)
async def update_project(
    project_id: str, payload: ProjectCreate, admin: UserPublic = Depends(require_admin)
) -> ProjectOut:
    db = get_database()
    project = await db.projects.find_one({"_id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    manager = await db.users.find_one({"_id": payload.manager_id})
    if not manager:
        raise HTTPException(status_code=404, detail="Manager not found")
    now = datetime.now(timezone.utc)
    await db.projects.update_one(
        {"_id": project_id},
        {
            "$set": {
                "name": payload.name,
                "description": payload.description,
                "manager_id": payload.manager_id,
                "manager_name": manager["full_name"],
                "updated_at": now,
            },
            "$addToSet": {
                "member_ids": payload.manager_id,
                "member_names": manager["full_name"],
            },
        },
    )
    await db.users.update_one({"_id": payload.manager_id}, {"$set": {"role": UserRole.PROJECT_MANAGER}})
    updated = await db.projects.find_one({"_id": project_id})
    if not updated:
        raise HTTPException(status_code=404, detail="Project not found")
    await record_audit_log(
        admin,
        "project.update",
        f"Updated project name={payload.name} manager_id={payload.manager_id}",
        resource_type="project",
        resource_id=project_id,
    )
    return _as_project_out(updated)


@router.delete("/{project_id}")
async def delete_project(project_id: str, admin: UserPublic = Depends(require_admin)) -> dict:
    enforce_data_deletes_allowed()
    db = get_database()
    proj = await db.projects.find_one({"_id": project_id})
    if not proj:
        raise HTTPException(status_code=404, detail="Project not found")
    await db.projects.delete_one({"_id": project_id})
    await db.tasks.delete_many({"project_id": project_id})
    await record_audit_log(
        admin,
        "project.delete",
        f"Deleted project name={proj.get('name', '')}",
        resource_type="project",
        resource_id=project_id,
    )
    return {"message": "Project deleted"}


@router.post("/{project_id}/join")
async def join_project(project_id: str, user: UserPublic = Depends(get_current_user)) -> dict:
    db = get_database()
    project = await db.projects.find_one({"_id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    await db.projects.update_one(
        {"_id": project_id},
        {
            "$addToSet": {"member_ids": user.id, "member_names": user.full_name},
            "$set": {"updated_at": datetime.now(timezone.utc)},
        },
    )
    await record_audit_log(
        user,
        "project.join",
        f"Joined project project_id={project_id}",
        resource_type="project",
        resource_id=project_id,
    )
    return {"message": "Joined project"}
