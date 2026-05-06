from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta, timezone

from fastapi import APIRouter, Depends

from app.api.deps import require_project_manager_only
from app.db.mongodb import get_database
from app.schemas.common import TaskPriority, TaskStatus
from app.schemas.user import UserPublic
from app.schemas.workload import TeamWorkloadResponse, WorkloadCell, WorkloadTaskBrief
from app.utils.task_score import score_numeric, score_optional_float
from app.utils.workdays import count_working_days_inclusive, is_non_working_day

router = APIRouter(prefix="/workload", tags=["workload"])

# Tasks without start or end: implicit 1 person-day spread over 5 working days.
DEFAULT_DAILY_LOAD_NO_DATES = 0.2

# Scheme A: warn when more than this many high+urgent tasks overlap the same member-day.
_MAX_HIGH_URGENT_TASKS_PER_DAY = 2


def _to_dt(value: object) -> datetime | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value if value.tzinfo else value.replace(tzinfo=timezone.utc)
    if isinstance(value, str):
        s = value.replace("Z", "+00:00")
        try:
            return datetime.fromisoformat(s)
        except ValueError:
            return None
    return None


def _to_date(value: object) -> date | None:
    dt = _to_dt(value)
    if not dt:
        return None
    return dt.astimezone(timezone.utc).date()


def _task_id(doc: dict) -> str:
    return str(doc.get("_id", ""))


def _add_one_month(d: date) -> date:
    year = d.year
    month = d.month + 1
    if month == 13:
        year += 1
        month = 1
    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def _counts_toward_load(status: object) -> bool:
    s = str(status or "").strip().lower()
    return s in (TaskStatus.IN_PROGRESS.value, TaskStatus.BLOCKED.value)


def _priority_key(raw: object) -> str:
    s = str(raw or TaskPriority.MEDIUM.value).strip().lower()
    if s in {p.value for p in TaskPriority}:
        return s
    return TaskPriority.MEDIUM.value


def _is_high_or_urgent(raw: object) -> bool:
    s = _priority_key(raw)
    return s in (TaskPriority.HIGH.value, TaskPriority.URGENT.value)


def _daily_load_for_dated_task(task: dict, st: date, et: date, d: date) -> float:
    """Person-days for this working day: min(score, N) / N over task working days in [st, et]."""
    if not (st <= d <= et):
        return 0.0
    if is_non_working_day(d):
        return 0.0
    n_work = count_working_days_inclusive(st, et)
    if n_work < 1:
        n_work = 1
    h = float(score_numeric(task.get("score")))
    h_eff = min(h, float(n_work))
    return h_eff / float(n_work)


def _task_to_brief(t: dict) -> WorkloadTaskBrief:
    return WorkloadTaskBrief(
        id=_task_id(t),
        title=str(t.get("title", "")),
        project_name=t.get("project_name"),
        start_time=_to_dt(t.get("start_time")),
        end_time=_to_dt(t.get("end_time")),
        progress=int(t.get("progress") or 0),
        score=score_optional_float(t.get("score")),
        priority=_priority_key(t.get("priority")),
    )


@router.get("/team", response_model=TeamWorkloadResponse)
async def team_workload(user: UserPublic = Depends(require_project_manager_only)) -> TeamWorkloadResponse:
    db = get_database()
    projects = await db.projects.find(
        {"$or": [{"manager_id": user.id}, {"manager_ids": user.id}]}
    ).to_list(length=2000)
    project_ids = [p["_id"] for p in projects]
    if not project_ids:
        return TeamWorkloadResponse(days=[], member_ids=[], member_names=[], cells=[])

    today = datetime.now(timezone.utc).date()
    current_week_monday = today - timedelta(days=today.weekday())
    start_d = current_week_monday - timedelta(days=7)
    end_exclusive = _add_one_month(start_d)
    total_days = max(1, (end_exclusive - start_d).days)
    days_list = [start_d + timedelta(days=i) for i in range(total_days)]
    days_list = [d for d in days_list if not is_non_working_day(d)]
    day_strs = [d.isoformat() for d in days_list]

    member_order: list[str] = []
    seen: set[str] = set()
    for p in projects:
        for mid in p.get("member_ids", []) or []:
            if mid not in seen:
                seen.add(mid)
                member_order.append(str(mid))

    tasks = await db.tasks.find({"project_id": {"$in": project_ids}}).to_list(length=5000)
    for t in tasks:
        oid = t.get("owner_id")
        if oid and str(oid) not in seen:
            seen.add(str(oid))
            member_order.append(str(oid))

    user_docs = await db.users.find({"_id": {"$in": member_order}}).to_list(length=2000)
    existing_member_ids = {str(u["_id"]) for u in user_docs}
    member_order = [mid for mid in member_order if mid in existing_member_ids]
    id_to_name = {str(u["_id"]): str(u.get("full_name") or u.get("username") or u["_id"]) for u in user_docs}
    member_names = [id_to_name[mid] for mid in member_order]

    active_tasks = [
        t
        for t in tasks
        if t.get("project_id") in project_ids and _counts_toward_load(t.get("status"))
    ]

    cells: list[WorkloadCell] = []
    for uid in member_order:
        full_name = id_to_name.get(uid, uid)
        for d in days_list:
            overlapping: list[dict] = []
            load_sum = 0.0
            high_urgent_count = 0

            for t in active_tasks:
                if str(t.get("owner_id")) != uid:
                    continue
                st = _to_date(t.get("start_time"))
                et = _to_date(t.get("end_time"))
                if st and et:
                    if st > et:
                        st, et = et, st
                    share = _daily_load_for_dated_task(t, st, et, d)
                    if share <= 0:
                        continue
                    load_sum += share
                    overlapping.append(t)
                    if _is_high_or_urgent(t.get("priority")):
                        high_urgent_count += 1
                else:
                    load_sum += DEFAULT_DAILY_LOAD_NO_DATES
                    overlapping.append(t)
                    if _is_high_or_urgent(t.get("priority")):
                        high_urgent_count += 1

            briefs = [_task_to_brief(t) for t in overlapping[:25]]
            cells.append(
                WorkloadCell(
                    user_id=uid,
                    full_name=full_name,
                    date=d.isoformat(),
                    load=round(load_sum, 4),
                    task_count=len(overlapping),
                    tasks=briefs,
                    high_urgent_task_count=high_urgent_count,
                    priority_warning=high_urgent_count > _MAX_HIGH_URGENT_TASKS_PER_DAY,
                )
            )

    return TeamWorkloadResponse(
        days=day_strs,
        member_ids=member_order,
        member_names=member_names,
        cells=cells,
    )
