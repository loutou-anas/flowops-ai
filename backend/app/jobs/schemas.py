from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator
from ..agents.schemas import TriageResult
from ..executions.schemas import ExecutionCreate, TraceStep

JobStatus = Literal["queued", "running", "pending_review", "approved", "rejected", "failed", "cancelled"]

class JobCreate(ExecutionCreate):
    pass

class RetryRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticket: str = Field(min_length=8, max_length=2000, strict=True)

    @field_validator("ticket", mode="before")
    @classmethod
    def strip(cls, value):
        return value.strip() if isinstance(value, str) else value

class ReviewRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["approve", "reject"]

class JobEvent(BaseModel):
    actor: str | None = None
    status: JobStatus
    created_at: datetime

class Job(BaseModel):
    id: UUID
    workflow_id: UUID | None
    workflow_name: str
    status: JobStatus
    attempt: int = Field(ge=1, le=3)
    retry_of: UUID | None
    result: TriageResult | None
    trace: list[TraceStep]
    error: str | None
    simulated_action: Literal["record_reviewed_recommendation"] | None
    created_at: datetime
    updated_at: datetime
    started_at: datetime | None
    reviewed_at: datetime | None
    submitted_by: str | None = None
    reviewed_by: str | None = None

class JobDetail(Job):
    events: list[JobEvent]

class JobPage(BaseModel):
    items: list[Job]
    total: int
    limit: int
    offset: int
