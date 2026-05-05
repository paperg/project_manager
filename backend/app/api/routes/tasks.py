from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.access import scoped_project_ids, task_scope_mongo_filter, user_can_access_task, user_can_use_project
from app.api.deps import enforce_data_deletes_allowed, get_current_user
from app.db.mongodb import get_database
from app.schemas.common import TaskPriority, TaskStatus, UserRole
from app.schemas.task import (
    TaskCreate,
    TaskGroupingLabelsResponse,
    TaskListResponse,
    TaskOut,
    TaskUpdate,
)
from app.schemas.user import UserPublic
from app.services.audit_log import record_audit_log
from app.utils.task_score import score_numeric, score_optional_float, scores_equal
from app.utils.workdays import clamp_person_days_for_done_task

router = APIRouter(prefix="/tasks", tags=["tasks"])


def _utc_calendar_date_start(dt: datetime) -> datetime:
    """UTC midnight for the calendar date of dt (for date-only end_time storage)."""
    d = dt.astimezone(timezone.utc).date()
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def _as_str(value: object, default: str) -> str:
    if value is None:
        return default
    return str(value)


def _same_value(key: str, old_value: object, new_value: object) -> bool:
    """Compare values with task-specific normalization (score precision compatibility)."""
    if key == "score":
        return scores_equal(old_value, new_value)
    return old_value == new_value


def _to_task_out(doc: dict) -> TaskOut:
    now = datetime.now(timezone.utc)
    return TaskOut(
        id=_as_str(doc.get("_id"), "unknown"),
        title=doc.get("title", "Untitled Task"),
        description=doc.get("description", ""),
        status=doc.get("status", TaskStatus.TODO),
        priority=doc.get("priority", TaskPriority.MEDIUM),
        progress=doc.get("progress", 0),
        start_time=doc.get("start_time"),
        end_time=doc.get("end_time"),
        project_id=doc.get("project_id"),
        project_name=doc.get("project_name"),
        score=score_optional_float(doc.get("score")),
        tags=doc.get("tags", []),
        main_task=_as_str(doc.get("main_task"), ""),
        module=_as_str(doc.get("module"), ""),
        owner_id=_as_str(doc.get("owner_id"), "unknown"),
        owner_name=doc.get("owner_name", "Unknown User"),
        created_at=doc.get("created_at", now),
        updated_at=doc.get("updated_at", now),
    )


def _merge_task_list_query(base: dict, scope_filter: dict | None) -> dict:
    if not scope_filter:
        return base
    if not base:
        return scope_filter
    return {"$and": [base, scope_filter]}


def _filters_dict(
    status: TaskStatus | None,
    priority: TaskPriority | None,
    owner_id: str | None,
    project_id: str | None,
) -> dict:
    q: dict = {}
    if status:
        q["status"] = status
    if priority:
        q["priority"] = priority
    if owner_id:
        q["owner_id"] = owner_id
    if project_id:
        q["project_id"] = project_id
    return q


@router.post("", response_model=TaskOut)
async def create_task(payload: TaskCreate, user: UserPublic = Depends(get_current_user)) -> TaskOut:
    db = get_database()
    now = datetime.now(timezone.utc)
    task_payload = payload.model_dump()
    project_id = task_payload.get("project_id")
    owner_id = task_payload.get("owner_id")
    owner_name = task_payload.get("owner_name")
    project_name = task_payload.get("project_name")

    if not project_id:
        raise HTTPException(status_code=400, detail="Project is required")

    project = await db.projects.find_one({"_id": project_id})
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    if not await user_can_use_project(user, project):
        raise HTTPException(status_code=403, detail="No permission for this project")
    project_name = project.get("name", "")

    if user.role == UserRole.ADMIN:
        if owner_id:
            owner_doc = await db.users.find_one({"_id": owner_id})
            if not owner_doc:
                raise HTTPException(status_code=404, detail="Owner not found")
            owner_name = owner_doc.get("full_name", owner_doc.get("username", ""))
        else:
            owner_id = user.id
            owner_name = user.full_name
    elif user.role == UserRole.PROJECT_MANAGER:
        if owner_id:
            owner_doc = await db.users.find_one({"_id": owner_id})
            if not owner_doc:
                raise HTTPException(status_code=404, detail="Owner not found")
            owner_name = owner_doc.get("full_name", owner_doc.get("username", ""))
        else:
            owner_id = user.id
            owner_name = user.full_name
    else:
        owner_id = user.id
        owner_name = user.full_name
        task_payload["score"] = None

    if isinstance(task_payload.get("main_task"), str):
        task_payload["main_task"] = task_payload["main_task"].strip()[:200]
    if isinstance(task_payload.get("module"), str):
        task_payload["module"] = task_payload["module"].strip()[:200]

    progress = int(task_payload.get("progress") or 0)
    if progress >= 100:
        task_payload["status"] = TaskStatus.DONE
    if task_payload.get("status") == TaskStatus.DONE:
        task_payload["progress"] = 100
        if not task_payload.get("end_time"):
            task_payload["end_time"] = _utc_calendar_date_start(now)

    task_doc = {
        "_id": f"task_{int(now.timestamp() * 1000)}_{user.id}",
        **task_payload,
        "project_id": project_id,
        "project_name": project_name,
        "owner_id": owner_id,
        "owner_name": owner_name,
        "created_at": now,
        "updated_at": now,
    }
    clamp_person_days_for_done_task(task_doc)
    await db.tasks.insert_one(task_doc)
    if task_doc.get("status") == TaskStatus.DONE:
        created_score = score_numeric(task_doc.get("score"))
        if created_score != 0:
            await db.users.update_one(
                {"_id": owner_id}, {"$inc": {"total_score": float(created_score)}}
            )
    await record_audit_log(
        user,
        "task.create",
        f"Created task title={task_doc.get('title', '')} status={task_doc.get('status', '')} owner_id={owner_id}",
        resource_type="task",
        resource_id=task_doc["_id"],
    )
    return _to_task_out(task_doc)


@router.get("/me", response_model=TaskListResponse)
async def get_my_tasks(
    status: TaskStatus | None = Query(default=None),
    priority: TaskPriority | None = Query(default=None),
    sort_by: str = Query(default="updated_at"),
    sort_order: int = Query(default=-1),
    user: UserPublic = Depends(get_current_user),
) -> TaskListResponse:
    db = get_database()
    # Members and project managers: "我的任务" lists only tasks they own (same rule for admins on this endpoint).
    query: dict = {"owner_id": user.id}
    if status:
        query["status"] = status
    if priority:
        query["priority"] = priority

    cursor = db.tasks.find(query).sort(sort_by, sort_order)
    docs = await cursor.to_list(length=1000)
    return TaskListResponse(total=len(docs), items=[_to_task_out(item) for item in docs])


@router.get("/all", response_model=TaskListResponse)
async def get_all_tasks(
    status: TaskStatus | None = Query(default=None),
    priority: TaskPriority | None = Query(default=None),
    owner_id: str | None = Query(default=None),
    project_id: str | None = Query(default=None),
    sort_by: str = Query(default="updated_at"),
    sort_order: int = Query(default=-1),
    user: UserPublic = Depends(get_current_user),
) -> TaskListResponse:
    db = get_database()
    scoped = await scoped_project_ids(user)
    if project_id is not None:
        if user.role == UserRole.USER:
            proj = await db.projects.find_one({"_id": project_id})
            if not proj or not await user_can_use_project(user, proj):
                raise HTTPException(status_code=403, detail="No permission for this project")
        elif scoped is not None and project_id not in scoped:
            raise HTTPException(status_code=403, detail="No permission for this project")
    if user.role == UserRole.USER:
        scope_filter: dict | None = {"owner_id": user.id}
    else:
        scope_filter = task_scope_mongo_filter(user, scoped)
    filters = _filters_dict(status, priority, owner_id, project_id)
    query = _merge_task_list_query(filters, scope_filter)

    docs = await db.tasks.find(query).sort(sort_by, sort_order).to_list(length=2000)
    return TaskListResponse(total=len(docs), items=[_to_task_out(item) for item in docs])


@router.get("/grouping-labels", response_model=TaskGroupingLabelsResponse)
async def get_task_grouping_labels(user: UserPublic = Depends(get_current_user)) -> TaskGroupingLabelsResponse:
    """Distinct non-empty main_task and module values from tasks visible to the user (for combobox options)."""
    db = get_database()
    scoped = await scoped_project_ids(user)
    if user.role == UserRole.USER:
        query: dict = {"owner_id": user.id}
    else:
        scope_filter = task_scope_mongo_filter(user, scoped)
        query = scope_filter if scope_filter is not None else {}

    raw_mains = await db.tasks.distinct("main_task", query)
    raw_mods = await db.tasks.distinct("module", query)
    mains = sorted({str(x).strip() for x in raw_mains if x is not None and str(x).strip()}, key=lambda s: s.lower())
    mods = sorted({str(x).strip() for x in raw_mods if x is not None and str(x).strip()}, key=lambda s: s.lower())
    return TaskGroupingLabelsResponse(main_tasks=mains, modules=mods)


@router.get("/{task_id}", response_model=TaskOut)
async def get_task(task_id: str, user: UserPublic = Depends(get_current_user)) -> TaskOut:
    db = get_database()
    task_doc = await db.tasks.find_one({"_id": task_id})
    if not task_doc:
        raise HTTPException(status_code=404, detail="Task not found")
    if not await user_can_access_task(user, task_doc):
        raise HTTPException(status_code=403, detail="No permission to access this task")
    return _to_task_out(task_doc)


@router.put("/{task_id}", response_model=TaskOut)
async def update_task(
    task_id: str, payload: TaskUpdate, user: UserPublic = Depends(get_current_user)
) -> TaskOut:
    db = get_database()
    task_doc = await db.tasks.find_one({"_id": task_id})
    if not task_doc:
        raise HTTPException(status_code=404, detail="Task not found")
    if not await user_can_access_task(user, task_doc):
        raise HTTPException(status_code=403, detail="No permission to update this task")

    patch = {k: v for k, v in payload.model_dump(exclude_none=True).items()}
    if "main_task" in patch and isinstance(patch["main_task"], str):
        patch["main_task"] = patch["main_task"].strip()[:200]
    if "module" in patch and isinstance(patch["module"], str):
        patch["module"] = patch["module"].strip()[:200]
    if user.role == UserRole.USER:
        patch.pop("score", None)
        patch.pop("owner_id", None)
        patch.pop("owner_name", None)

    if patch.get("owner_id"):
        owner_doc = await db.users.find_one({"_id": patch["owner_id"]})
        if not owner_doc:
            raise HTTPException(status_code=404, detail="Owner not found")
        patch["owner_name"] = owner_doc.get("full_name", owner_doc.get("username", ""))
    if patch.get("project_id"):
        project = await db.projects.find_one({"_id": patch["project_id"]})
        if not project:
            raise HTTPException(status_code=404, detail="Project not found")
        if not await user_can_use_project(user, project):
            raise HTTPException(status_code=403, detail="No permission to move task to this project")
        patch["project_name"] = project.get("name", "")

    if patch.get("status") == TaskStatus.DONE:
        patch["progress"] = 100
    if patch.get("progress") is not None and int(patch.get("progress") or 0) >= 100:
        patch["status"] = TaskStatus.DONE

    became_done = False
    if patch.get("status") == TaskStatus.DONE and task_doc.get("status") != TaskStatus.DONE:
        became_done = True
    if patch.get("progress") is not None:
        old_progress = int(task_doc.get("progress") or 0)
        new_progress = int(patch.get("progress") or 0)
        if old_progress < 100 <= new_progress:
            became_done = True
    if became_done and "end_time" not in patch:
        patch["end_time"] = _utc_calendar_date_start(datetime.now(timezone.utc))

    merged = {**task_doc, **patch}
    pre_clamp_score = score_optional_float(merged.get("score"))
    clamp_person_days_for_done_task(merged)
    post_clamp_score = score_optional_float(merged.get("score"))
    if not scores_equal(pre_clamp_score, post_clamp_score):
        patch["score"] = merged["score"]

    # Only non-score effective changes should bump updated_at; score-only updates should not trigger summary highlight.
    changed_non_score = False
    for key, new_value in patch.items():
        if key == "score":
            continue
        if not _same_value(key, task_doc.get(key), new_value):
            changed_non_score = True
            break

    prev_status = task_doc.get("status")
    prev_score = score_numeric(task_doc.get("score"))
    if changed_non_score:
        patch["updated_at"] = datetime.now(timezone.utc)
    await db.tasks.update_one({"_id": task_id}, {"$set": patch})
    updated = await db.tasks.find_one({"_id": task_id})
    if not updated:
        raise HTTPException(status_code=404, detail="Task not found")
    next_status = updated.get("status")
    next_score = score_numeric(updated.get("score"))
    delta = 0.0
    if prev_status != TaskStatus.DONE and next_status == TaskStatus.DONE:
        delta = next_score
    elif prev_status == TaskStatus.DONE and next_status == TaskStatus.DONE:
        delta = next_score - prev_score
    elif prev_status == TaskStatus.DONE and next_status != TaskStatus.DONE:
        delta = -prev_score
    if delta != 0:
        await db.users.update_one(
            {"_id": updated["owner_id"]}, {"$inc": {"total_score": float(delta)}}
        )
    changed_keys = ",".join(sorted(patch.keys()))
    await record_audit_log(
        user,
        "task.update",
        f"Updated task status {prev_status} -> {next_status}; changed={changed_keys}",
        resource_type="task",
        resource_id=task_id,
    )
    return _to_task_out(updated)


@router.delete("/{task_id}")
async def delete_task(task_id: str, user: UserPublic = Depends(get_current_user)) -> dict:
    enforce_data_deletes_allowed()
    db = get_database()
    task_doc = await db.tasks.find_one({"_id": task_id})
    if not task_doc:
        raise HTTPException(status_code=404, detail="Task not found")
    if not await user_can_access_task(user, task_doc):
        raise HTTPException(status_code=403, detail="No permission to delete this task")

    await db.tasks.delete_one({"_id": task_id})
    await record_audit_log(
        user,
        "task.delete",
        f"Deleted task title={task_doc.get('title', '')}",
        resource_type="task",
        resource_id=task_id,
    )
    return {"message": "Task deleted"}


@router.post("/member", response_model=TaskOut)
async def create_task_for_member(payload: TaskCreate, user: UserPublic = Depends(get_current_user)) -> TaskOut:
    return await create_task(payload, user)


@router.put("/member/{task_id}", response_model=TaskOut)
async def update_task_for_member(
    task_id: str, payload: TaskUpdate, user: UserPublic = Depends(get_current_user)
) -> TaskOut:
    return await update_task(task_id, payload, user)


@router.delete("/member/{task_id}")
async def delete_task_for_member(task_id: str, user: UserPublic = Depends(get_current_user)) -> dict:
    return await delete_task(task_id, user)
