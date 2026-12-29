"""The model selects a bounded plan. It cannot provide arbitrary arguments."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator

Intent = Literal["delivery_issue", "refund_request", "account_access", "billing_issue", "product_question", "other"]
Priority = Literal["low", "normal", "high"]
Tool = Literal["none", "lookup_order", "lookup_policy"]
ToolStatus = Literal["not_requested", "ok", "blocked", "missing_order_id", "ambiguous_order_id", "not_found"]


class TriageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    ticket: str = Field(min_length=8, max_length=2000)

    @field_validator("ticket", mode="before")
    @classmethod
    def strip(cls, value):
        return value.strip() if isinstance(value, str) else value


class Plan(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    intent: Intent
    priority: Priority
    tool: Tool


class ToolResult(BaseModel):
    name: Tool
    status: ToolStatus
    evidence: dict[str, str] = Field(default_factory=dict)


class AgentStatus(BaseModel):
    provider: Literal["demo", "ollama"]
    mode: Literal["deterministic_demo", "local_llm"]
    model: str | None
    available: bool


class TriageResult(BaseModel):
    provider: Literal["demo", "ollama"]
    mode: Literal["deterministic_demo", "local_llm"]
    model: str | None
    intent: Intent
    priority: Priority
    tool: ToolResult
    recommendation: str
    latency_ms: int = Field(ge=0)
    requires_human_review: Literal[True] = True
