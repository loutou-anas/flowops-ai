from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator
from ..agents.schemas import TriageResult

Node = Literal["intake", "classify", "authorize", "tool", "skip", "blocked", "recommend"]
StepStatus = Literal["ok", "skipped", "blocked", "error"]


class ExecutionCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    workflow_id: UUID
    ticket: str = Field(min_length=8, max_length=2000, strict=True)

    @field_validator("ticket", mode="before")
    @classmethod
    def strip(cls, value):
        return value.strip() if isinstance(value, str) else value


class TraceStep(BaseModel):
    node: Node
    status: StepStatus
    detail: str = Field(max_length=200)
    duration_ms: int = Field(ge=0)


class Execution(BaseModel):
    id: UUID
    workflow_id: UUID | None
    workflow_name: str
    provider: Literal["demo", "ollama"]
    mode: Literal["deterministic_demo", "local_llm"]
    model: str | None
    status: Literal["running", "completed", "failed"]
    result: TriageResult | None
    trace: list[TraceStep] = Field(max_length=10)
    error: str | None
    latency_ms: int | None
    created_at: datetime
    finished_at: datetime | None


class ExecutionPage(BaseModel):
    items: list[Execution]
    total: int
    limit: int
    offset: int
