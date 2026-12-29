"""Read-only, in-memory tools. No network, database mutation, or side effects."""
import re
from .schemas import Plan, ToolResult

# Fabricated IDs and status values. No real names or contact data.
DEMO_ORDERS = {
    "ORD-1001": {"order_status": "IN_TRANSIT", "delivery_eta": "2 business days"},
    "ORD-1002": {"order_status": "DELIVERED", "delivery_eta": "Delivered; review confirmation"},
    "ORD-1003": {"order_status": "PROCESSING", "delivery_eta": "Not yet available"},
}
POLICIES = {
    "returns": "Demo policy: review eligible returns within 30 days; approval is required.",
    "shipping": "Demo policy: investigate delayed deliveries before promising a resolution.",
    "account": "Demo policy: use an approved identity verification channel; do not request passwords.",
}
ORDER_PATTERN = re.compile(r"\bORD-[0-9]{4}\b", re.IGNORECASE | re.ASCII)
ORDER_INTENTS = {"delivery_issue", "refund_request"}
POLICY_TOPIC = {"delivery_issue": "shipping", "refund_request": "returns", "account_access": "account"}


def tool_allowed(plan: Plan) -> bool:
    return (
        plan.tool == "none"
        or (plan.tool == "lookup_order" and plan.intent in ORDER_INTENTS)
        or (plan.tool == "lookup_policy" and plan.intent in POLICY_TOPIC)
    )


def dispatch(plan: Plan, ticket: str) -> ToolResult:
    if plan.tool == "none":
        return ToolResult(name="none", status="not_requested")
    if not tool_allowed(plan):
        return ToolResult(name=plan.tool, status="blocked")
    if plan.tool == "lookup_order":
        ids = sorted(set(match.upper() for match in ORDER_PATTERN.findall(ticket)))
        if not ids:
            return ToolResult(name=plan.tool, status="missing_order_id")
        if len(ids) != 1:
            return ToolResult(name=plan.tool, status="ambiguous_order_id")
        order_id = ids[0]
        order = DEMO_ORDERS.get(order_id)
        if order is None:
            return ToolResult(name=plan.tool, status="not_found", evidence={"order_id": order_id})
        return ToolResult(name=plan.tool, status="ok", evidence={"order_id": order_id, **order})
    if plan.tool == "lookup_policy":
        topic = POLICY_TOPIC.get(plan.intent)
        if topic is None:
            return ToolResult(name=plan.tool, status="blocked")
        return ToolResult(name=plan.tool, status="ok", evidence={"topic": topic, "policy": POLICIES[topic]})
    # Defense in depth: no dynamic lookup, eval, shell, arbitrary arguments or calls.
    raise ValueError("Unsupported tool")


def recommend(plan: Plan, result: ToolResult) -> str:
    """Recommendations are generated from validated labels and evidence, not model prose."""
    if result.status == "blocked":
        return "The proposed tool is incompatible with this intent. Refer the ticket for human review."
    if result.status in {"missing_order_id", "ambiguous_order_id"}:
        return "Ask the customer for one valid demo order reference before reviewing the order."
    if result.status == "not_found":
        return "The order reference was not found in the demo dataset. Ask for clarification."
    if result.name == "lookup_order" and result.status == "ok":
        return f"Review the demo order status ({result.evidence['order_status']}) and confirm the appropriate response. Do not promise delivery or approve a refund."
    if result.name == "lookup_policy" and result.status == "ok":
        return "Review the returned demo policy and prepare a human-approved next step. Do not execute any action."
    actions = {
        "delivery_issue": "Request an order reference and review delivery details.",
        "refund_request": "Review eligibility and route the refund request for approval.",
        "account_access": "Route to approved identity verification; never request passwords.",
        "billing_issue": "Route the billing concern to an authorized billing reviewer.",
        "product_question": "Prepare a response using verified product information.",
        "other": "Request clarification and route to an appropriate reviewer.",
    }
    return actions[plan.intent]
