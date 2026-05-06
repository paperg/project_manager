from datetime import datetime

from pydantic import BaseModel, Field


class ProjectBase(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    manager_ids: list[str] = Field(default_factory=list)
    manager_names: list[str] = Field(default_factory=list)
    # Legacy compatibility fields mirrored from first manager.
    manager_id: str
    manager_name: str
    member_ids: list[str] = Field(default_factory=list)
    member_names: list[str] = Field(default_factory=list)


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    description: str = ""
    manager_ids: list[str] = Field(min_length=1)


class ProjectOut(ProjectBase):
    id: str
    created_at: datetime
    updated_at: datetime
