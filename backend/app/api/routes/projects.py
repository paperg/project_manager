from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException

from app.api.deps import (
    enforce_data_deletes_allowed,
    get_current_user,
    require_admin,
    require_admin_or_project_manager,
)
from app.db.mongodb import get_database
from app.schemas.common import UserRole
from app.schemas.project import ProjectCreate, ProjectOut
from app.schemas.user import UserPublic
from app.services.audit_log import record_audit_log
router = APIRouter(prefix="/projects", tags=["projects"])


def _normalized_managers(doc: dict) -> tuple[list[str], list[str]]:
    manager_ids = [str(x) for x in (doc.get("manager_ids") or []) if str(x)]
    manager_names = [str(x) for x in (doc.get("manager_names") or [])]
    if not manager_ids and doc.get("manager_id"):
        manager_ids = [str(doc.get("manager_id"))]
    if not manager_names and doc.get("manager_name"):
        manager_names = [str(doc.get("manager_name"))]
    if len(manager_names) < len(manager_ids):
        manager_names.extend([""] * (len(manager_ids) - len(manager_names)))
    return manager_ids, manager_names[: len(manager_ids)]


def _as_project_out(doc: dict) -> ProjectOut:
    now = datetime.now(timezone.utc)
    manager_ids, manager_names = _normalized_managers(doc)
    primary_manager_id = manager_ids[0] if manager_ids else ""
    primary_manager_name = manager_names[0] if manager_names else ""
    return ProjectOut(
        id=str(doc.get("_id")),
        name=doc.get("name", ""),
        description=doc.get("description", ""),
        manager_ids=manager_ids,
        manager_names=manager_names,
        manager_id=primary_manager_id,
        manager_name=primary_manager_name,
        member_ids=doc.get("member_ids", []),
        member_names=doc.get("member_names", []),
        created_at=doc.get("created_at", now),
        updated_at=doc.get("updated_at", now),
    )


async def _resolve_manager_users(manager_ids: list[str]) -> list[dict]:
    uniq_manager_ids = list(dict.fromkeys([str(x).strip() for x in manager_ids if str(x).strip()]))
    if not uniq_manager_ids:
        raise HTTPException(status_code=400, detail="At least one manager is required")
    db = get_database()
    users = await db.users.find({"_id": {"$in": uniq_manager_ids}}).to_list(length=5000)
    by_id = {str(u["_id"]): u for u in users}
    missing = [uid for uid in uniq_manager_ids if uid not in by_id]
    if missing:
        raise HTTPException(status_code=404, detail=f"Manager not found: {missing[0]}")
    return [by_id[uid] for uid in uniq_manager_ids]


def _can_manage_project(user: UserPublic, project_doc: dict) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    manager_ids, _ = _normalized_managers(project_doc)
    return user.id in manager_ids


@router.get("", response_model=list[ProjectOut])
async def list_projects(user: UserPublic = Depends(get_current_user)) -> list[ProjectOut]:
    db = get_database()
    if user.role == UserRole.ADMIN:
        query: dict = {}
    elif user.role == UserRole.PROJECT_MANAGER:
        query = {"$or": [{"manager_id": user.id}, {"manager_ids": user.id}]}
    else:
        # Members may browse all projects to join; task data remains scoped to joined projects only.
        query = {}
    docs = await db.projects.find(query).sort("updated_at", -1).to_list(length=2000)
    return [_as_project_out(item) for item in docs]


@router.post("", response_model=ProjectOut)
async def create_project(payload: ProjectCreate, admin: UserPublic = Depends(require_admin)) -> ProjectOut:
    db = get_database()
    managers = await _resolve_manager_users(payload.manager_ids)
    manager_ids = [str(u["_id"]) for u in managers]
    manager_names = [str(u.get("full_name") or u.get("username") or u["_id"]) for u in managers]
    now = datetime.now(timezone.utc)
    project_doc = {
        "_id": f"proj_{int(now.timestamp() * 1000)}",
        "name": payload.name,
        "description": payload.description,
        "manager_ids": manager_ids,
        "manager_names": manager_names,
        "manager_id": manager_ids[0],
        "manager_name": manager_names[0],
        "member_ids": manager_ids[:],
        "member_names": manager_names[:],
        "created_at": now,
        "updated_at": now,
    }
    await db.projects.insert_one(project_doc)
    await db.users.update_many({"_id": {"$in": manager_ids}}, {"$set": {"role": UserRole.PROJECT_MANAGER}})
    await record_audit_log(
        admin,
        "project.create",
        f"Created project name={payload.name} manager_ids={','.join(manager_ids)}",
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
    managers = await _resolve_manager_users(payload.manager_ids)
    manager_ids = [str(u["_id"]) for u in managers]
    manager_names = [str(u.get("full_name") or u.get("username") or u["_id"]) for u in managers]
    existing_member_ids = [str(x) for x in (project.get("member_ids") or []) if str(x)]
    existing_member_names = [str(x) for x in (project.get("member_names") or [])]
    member_name_map = {
        mid: existing_member_names[idx] if idx < len(existing_member_names) else mid
        for idx, mid in enumerate(existing_member_ids)
    }
    for idx, mid in enumerate(manager_ids):
        member_name_map[mid] = manager_names[idx]
    merged_member_ids = list(dict.fromkeys(existing_member_ids + manager_ids))
    merged_member_names = [member_name_map.get(mid, mid) for mid in merged_member_ids]
    now = datetime.now(timezone.utc)
    await db.projects.update_one(
        {"_id": project_id},
        {
            "$set": {
                "name": payload.name,
                "description": payload.description,
                "manager_ids": manager_ids,
                "manager_names": manager_names,
                "manager_id": manager_ids[0],
                "manager_name": manager_names[0],
                "member_ids": merged_member_ids,
                "member_names": merged_member_names,
                "updated_at": now,
            },
        },
    )
    await db.users.update_many({"_id": {"$in": manager_ids}}, {"$set": {"role": UserRole.PROJECT_MANAGER}})
    updated = await db.projects.find_one({"_id": project_id})
    if not updated:
        raise HTTPException(status_code=404, detail="Project not found")
    await record_audit_log(
        admin,
        "project.update",
        f"Updated project name={payload.name} manager_ids={','.join(manager_ids)}",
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


@router.delete("/{project_id}/managers/{user_id}", response_model=ProjectOut)
async def remove_project_manager(
    project_id: str, user_id: str, actor: UserPublic = Depends(require_admin_or_project_manager)
) -> ProjectOut:
    db = get_database()
    project = await db.projects.find_one({"_id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not _can_manage_project(actor, project):
        raise HTTPException(status_code=403, detail="No permission to manage this project")

    manager_ids, manager_names = _normalized_managers(project)
    if user_id not in manager_ids:
        raise HTTPException(status_code=404, detail="Manager not found in this project")
    if len(manager_ids) <= 1:
        raise HTTPException(status_code=400, detail="Project must keep at least one manager")

    idx = manager_ids.index(user_id)
    removed_name = manager_names[idx] if idx < len(manager_names) else user_id
    manager_ids.pop(idx)
    if idx < len(manager_names):
        manager_names.pop(idx)
    now = datetime.now(timezone.utc)
    await db.projects.update_one(
        {"_id": project_id},
        {
            "$set": {
                "manager_ids": manager_ids,
                "manager_names": manager_names,
                "manager_id": manager_ids[0],
                "manager_name": manager_names[0],
                "updated_at": now,
            }
        },
    )
    updated = await db.projects.find_one({"_id": project_id})
    if not updated:
        raise HTTPException(status_code=404, detail="Project not found")
    await record_audit_log(
        actor,
        "project.manager.remove",
        f"Removed manager user_id={user_id} name={removed_name}",
        resource_type="project",
        resource_id=project_id,
    )
    return _as_project_out(updated)


@router.delete("/{project_id}/members/{user_id}", response_model=ProjectOut)
async def remove_project_member(
    project_id: str, user_id: str, actor: UserPublic = Depends(require_admin_or_project_manager)
) -> ProjectOut:
    db = get_database()
    project = await db.projects.find_one({"_id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not _can_manage_project(actor, project):
        raise HTTPException(status_code=403, detail="No permission to manage this project")

    manager_ids, _ = _normalized_managers(project)
    if user_id in manager_ids:
        raise HTTPException(status_code=400, detail="Remove manager role first, then remove member")

    member_ids = [str(x) for x in (project.get("member_ids") or []) if str(x)]
    member_names = [str(x) for x in (project.get("member_names") or [])]
    if user_id not in member_ids:
        raise HTTPException(status_code=404, detail="Member not found in this project")

    idx = member_ids.index(user_id)
    removed_name = member_names[idx] if idx < len(member_names) else user_id
    member_ids.pop(idx)
    if idx < len(member_names):
        member_names.pop(idx)
    now = datetime.now(timezone.utc)
    await db.projects.update_one(
        {"_id": project_id},
        {
            "$set": {
                "member_ids": member_ids,
                "member_names": member_names,
                "updated_at": now,
            }
        },
    )
    updated = await db.projects.find_one({"_id": project_id})
    if not updated:
        raise HTTPException(status_code=404, detail="Project not found")
    await record_audit_log(
        actor,
        "project.member.remove",
        f"Removed member user_id={user_id} name={removed_name}",
        resource_type="project",
        resource_id=project_id,
    )
    return _as_project_out(updated)
