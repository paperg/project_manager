from datetime import datetime

from pydantic import BaseModel, Field


class WorkloadTaskBrief(BaseModel):
    id: str
    title: str
    project_name: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    progress: int = 0
    score: float | None = None
    priority: str | None = None


class WorkloadCell(BaseModel):
    user_id: str
    full_name: str
    date: str
    load: float
    task_count: int
    tasks: list[WorkloadTaskBrief] = Field(default_factory=list)
    # Concurrent high/urgent tasks on this member-day (scheme A cap in API consumer).
    high_urgent_task_count: int = 0
    priority_warning: bool = False


class TeamWorkloadResponse(BaseModel):
    days: list[str]
    member_ids: list[str]
    member_names: list[str]
    cells: list[WorkloadCell]
