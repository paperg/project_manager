from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field

from app.schemas.common import TaskPriority, TaskStatus


class TaskBase(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    description: str = ""
    status: TaskStatus = TaskStatus.TODO
    priority: TaskPriority = TaskPriority.MEDIUM
    progress: int = Field(default=0, ge=0, le=100)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    score: Optional[float] = None
    tags: list[str] = Field(default_factory=list)
    main_task: str = Field(default="", max_length=200)
    module: str = Field(default="", max_length=200)


class TaskCreate(TaskBase):
    project_id: str = Field(min_length=1)


class TaskUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=200)
    description: Optional[str] = None
    status: Optional[TaskStatus] = None
    priority: Optional[TaskPriority] = None
    progress: Optional[int] = Field(default=None, ge=0, le=100)
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    project_id: Optional[str] = None
    project_name: Optional[str] = None
    owner_id: Optional[str] = None
    owner_name: Optional[str] = None
    score: Optional[float] = None
    tags: Optional[list[str]] = None
    main_task: Optional[str] = Field(default=None, max_length=200)
    module: Optional[str] = Field(default=None, max_length=200)


class TaskOut(TaskBase):
    id: str
    owner_id: str
    owner_name: str
    created_at: datetime
    updated_at: datetime


class TaskListResponse(BaseModel):
    total: int
    items: list[TaskOut]


class TaskGroupingLabelsResponse(BaseModel):
    main_tasks: list[str]
    modules: list[str]
