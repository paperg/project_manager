"""Project-scoped data access: admin = full; PM = managed projects; member = joined projects."""

from app.db.mongodb import get_database
from app.schemas.common import UserRole
from app.schemas.user import UserPublic


async def scoped_project_ids(user: UserPublic) -> list[str] | None:
    """
    Project ids the user may use for task data.
    None = no restriction (admin, all projects).
    """
    if user.role == UserRole.ADMIN:
        return None
    db = get_database()
    if user.role == UserRole.PROJECT_MANAGER:
        docs = await db.projects.find(
            {"$or": [{"manager_id": user.id}, {"manager_ids": user.id}]}, {"_id": 1}
        ).to_list(length=2000)
        return [d["_id"] for d in docs]
    docs = await db.projects.find({"member_ids": user.id}, {"_id": 1}).to_list(length=2000)
    return [d["_id"] for d in docs]


def task_scope_mongo_filter(user: UserPublic, project_ids: list[str] | None) -> dict | None:
    """
    Filter so users only see tasks in their projects or tasks they own (legacy / personal).
    None means no extra filter (admin).
    """
    if project_ids is None:
        return None
    return {"$or": [{"project_id": {"$in": project_ids}}, {"owner_id": user.id}]}


async def user_can_access_task(user: UserPublic, task_doc: dict) -> bool:
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.USER:
        return task_doc.get("owner_id") == user.id
    # Project managers: any task in projects they manage, or tasks they own.
    project_ids = await scoped_project_ids(user)
    pid = task_doc.get("project_id")
    if pid and project_ids is not None and pid in project_ids:
        return True
    if task_doc.get("owner_id") == user.id:
        return True
    return False


async def user_can_use_project(user: UserPublic, project: dict) -> bool:
    """Whether the user may create tasks or move tasks into this project."""
    if user.role == UserRole.ADMIN:
        return True
    if user.role == UserRole.PROJECT_MANAGER:
        manager_ids = [str(x) for x in (project.get("manager_ids") or []) if str(x)]
        if not manager_ids and project.get("manager_id"):
            manager_ids = [str(project.get("manager_id"))]
        return user.id in manager_ids
    return user.id in project.get("member_ids", [])
