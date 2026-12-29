"""Synchronous bounded workflow executions and durable audit history."""
import logging
import time
from typing import Annotated
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query
from ..agents.routes import ProviderDep, semaphore
from ..agents.providers import ProviderInvalid, ProviderUnavailable
from .graph import run_graph
from ..auth.security import UserDep, WriterDep
from .repository import ExecutionRepository, get_execution_repository
from .schemas import Execution, ExecutionCreate, ExecutionPage, TraceStep

router = APIRouter(prefix="/api/v1/executions", tags=["workflow executions"])
RepoDep = Annotated[ExecutionRepository, Depends(get_execution_repository)]
logger = logging.getLogger("flowops.executions")


def unavailable():
    logger.warning("Execution storage unavailable.")
    return HTTPException(503, detail="Execution storage unavailable. Inspect history before retrying.")


@router.get("", response_model=ExecutionPage)
def list_executions(repo: RepoDep, user: UserDep, limit: Annotated[int, Query(ge=1, le=50)] = 10,
                    offset: Annotated[int, Query(ge=0, le=1000000)] = 0):
    try:
        return repo.list(limit, offset)
    except Exception:
        raise unavailable() from None


@router.get("/{execution_id}", response_model=Execution)
def get_execution(execution_id: UUID, repo: RepoDep, user: UserDep):
    try:
        row = repo.get(execution_id)
    except Exception:
        raise unavailable() from None
    if row is None:
        raise HTTPException(404, detail="Execution not found.")
    return row


@router.post("", response_model=Execution, status_code=201)
def execute(data: ExecutionCreate, repo: RepoDep, provider: ProviderDep, user: WriterDep):
    # Share the playground semaphore; no concurrent provider calls in this API process.
    if not semaphore.acquire(blocking=False):
        raise HTTPException(429, detail="An agent request is already running. Try again later.")
    started = time.monotonic()
    trace: list[TraceStep] = []
    try:
        status = provider.status()
        try:
            row = repo.start(data.workflow_id, status)
        except Exception:
            raise unavailable() from None
        if row is None:
            raise HTTPException(404, detail="Workflow draft not found.")
        result = None
        error = None
        try:
            result = run_graph(provider, status, data.ticket, trace)
        except ProviderUnavailable:
            error = "Configured provider unavailable or timed out."
        except ProviderInvalid:
            error = "Model returned invalid structured output."
        except Exception:
            logger.warning("Graph execution failed.")
            error = "Workflow graph execution failed."
        try:
            return repo.finish(row["id"], trace, round((time.monotonic()-started)*1000), result=result, error=error)
        except Exception:
            raise unavailable() from None
    finally:
        semaphore.release()
