"""A finite LangGraph DAG with one provider call and no autonomous side effects."""
import time
from typing import NotRequired
from typing_extensions import TypedDict
from langgraph.graph import StateGraph, START, END
from ..agents.providers import Provider, ProviderUnavailable
from ..agents.schemas import AgentStatus, Plan, ToolResult, TriageResult
from ..agents.tools import dispatch, recommend, tool_allowed
from .schemas import TraceStep, Node, StepStatus


class GraphState(TypedDict):
    ticket: str
    plan: NotRequired[Plan]
    tool: NotRequired[ToolResult]
    recommendation: NotRequired[str]


def run_graph(provider: Provider, provider_status: AgentStatus, ticket: str, trace: list[TraceStep]) -> TriageResult:
    started = time.monotonic()

    def record(node: Node, status: StepStatus, detail: str, start: float):
        trace.append(TraceStep(node=node, status=status, detail=detail, duration_ms=round((time.monotonic() - start) * 1000)))

    def intake(state: GraphState):
        start = time.monotonic()
        record("intake", "ok", "Bounded ticket accepted; raw text not retained in the final result.", start)
        return {}

    def classify(state: GraphState):
        start = time.monotonic()
        try:
            if not provider_status.available:
                raise ProviderUnavailable("Configured provider unavailable.")
            plan = provider.plan(state["ticket"])
        except Exception:
            record("classify", "error", "Provider failed or returned an invalid plan.", start)
            raise
        record("classify", "ok", f"{plan.intent} / {plan.priority} / {plan.tool}", start)
        return {"plan": plan}

    def authorize(state: GraphState):
        start = time.monotonic()
        allowed = tool_allowed(state["plan"])
        record("authorize", "ok" if allowed else "blocked",
               "Validated tool allowlist and intent compatibility." if allowed else "Incompatible tool proposal blocked.", start)
        return {}

    def branch(state: GraphState):
        if not tool_allowed(state["plan"]):
            return "blocked"
        if state["plan"].tool == "none":
            return "skip"
        return "tool"

    def tool(state: GraphState):
        start = time.monotonic()
        result = dispatch(state["plan"], state["ticket"])
        record("tool", "ok", f"Read-only demo tool outcome: {result.status}", start)
        return {"tool": result}

    def skip(state: GraphState):
        start = time.monotonic()
        result = ToolResult(name="none", status="not_requested")
        record("skip", "skipped", "No tool requested.", start)
        return {"tool": result}

    def blocked(state: GraphState):
        start = time.monotonic()
        result = ToolResult(name=state["plan"].tool, status="blocked")
        record("blocked", "blocked", "Tool not dispatched.", start)
        return {"tool": result}

    def recommendation(state: GraphState):
        start = time.monotonic()
        text = recommend(state["plan"], state["tool"])
        record("recommend", "ok", "Deterministic recommendation; human review required.", start)
        return {"recommendation": text}

    graph = StateGraph(GraphState)
    for name, node in [("intake", intake), ("classify", classify), ("authorize", authorize),
                       ("tool", tool), ("skip", skip), ("blocked", blocked), ("recommend", recommendation)]:
        graph.add_node(name, node)
    graph.add_edge(START, "intake")
    graph.add_edge("intake", "classify")
    graph.add_edge("classify", "authorize")
    graph.add_conditional_edges("authorize", branch, {"tool": "tool", "skip": "skip", "blocked": "blocked"})
    for name in ("tool", "skip", "blocked"):
        graph.add_edge(name, "recommend")
    graph.add_edge("recommend", END)
    state = graph.compile().invoke({"ticket": ticket}, config={"recursion_limit": 10})
    return TriageResult(
        provider=provider_status.provider, mode=provider_status.mode, model=provider_status.model,
        intent=state["plan"].intent, priority=state["plan"].priority, tool=state["tool"],
        recommendation=state["recommendation"], latency_ms=round((time.monotonic() - started)*1000),
    )
