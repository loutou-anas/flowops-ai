from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator


class WorkflowCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    description: str = Field(default="", max_length=400)

    @field_validator("name", "description", mode="before")
    @classmethod
    def strip_whitespace(cls, value):
        return value.strip() if isinstance(value, str) else value


class Workflow(BaseModel):
    id: UUID
    name: str
    description: str
    status: Literal["draft"]
    created_at: datetime


class WorkflowPage(BaseModel):
    items: list[Workflow]
    total: int
    limit: int
    offset: int
