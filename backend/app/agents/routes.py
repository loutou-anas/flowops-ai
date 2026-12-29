"""Single-flight, bounded playground endpoint. No agent runs are persisted."""
from typing import Annotated
import threading
import time
import logging
from fastapi import APIRouter, Depends, HTTPException
from .providers import Provider, ProviderUnavailable, ProviderInvalid, get_provider
from .schemas import AgentStatus, TriageRequest, TriageResult
from .tools import dispatch, recommend
from ..auth.security import UserDep, WriterDep

router = APIRouter(prefix="/api/v1/agents", tags=["agent playground"])
semaphore = threading.BoundedSemaphore(1)
logger = logging.getLogger("flowops.agent")


def resolve_provider() -> Provider:
    try:
        return get_provider()
    except ProviderUnavailable:
        raise HTTPException(status_code=503, detail="Agent provider is not configured correctly.") from None


ProviderDep = Annotated[Provider, Depends(resolve_provider)]


@router.get("/status", response_model=AgentStatus)
def status(provider: ProviderDep, user: UserDep):
    return provider.status()


@router.post("/triage", response_model=TriageResult)
def triage(data: TriageRequest, provider: ProviderDep, user: WriterDep):
    if not semaphore.acquire(blocking=False):
        raise HTTPException(status_code=429, detail="An agent request is already running. Try again later.")
    started = time.monotonic()
    try:
        provider_status = provider.status()
        if not provider_status.available:
            raise ProviderUnavailable("Model service or configured model is not ready.")
        plan = provider.plan(data.ticket)
        tool_result = dispatch(plan, data.ticket)
        return TriageResult(
            provider=provider_status.provider,
            mode=provider_status.mode,
            model=provider_status.model,
            intent=plan.intent,
            priority=plan.priority,
            tool=tool_result,
            recommendation=recommend(plan, tool_result),
            latency_ms=round((time.monotonic() - started) * 1000),
        )
    except ProviderUnavailable:
        logger.warning("Configured agent provider unavailable.")
        raise HTTPException(status_code=503, detail="Agent provider unavailable. Check model installation and try again.") from None
    except ProviderInvalid:
        logger.warning("Agent provider returned invalid output.")
        raise HTTPException(status_code=502, detail="Agent returned invalid structured output. No tool was executed.") from None
    finally:
        semaphore.release()
