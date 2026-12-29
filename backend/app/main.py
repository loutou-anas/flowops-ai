from typing import Annotated
from uuid import UUID
import logging
from fastapi import Depends, FastAPI, HTTPException, Query, Response
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from .metrics import install_metrics
from .repository import WorkflowRepository, get_repository
from .agents.routes import router as agent_router
from .executions.routes import router as executions_router
from .jobs.routes import router as jobs_router
from .auth.routes import router as auth_router
from .auth.security import UserDep, WriterDep, AdminDep, secret
from .schemas import Workflow, WorkflowCreate, WorkflowPage

VERSION = "0.6.0"
logger = logging.getLogger("flowops")
app = FastAPI(title="FlowOps AI", version=VERSION, description="Local workflow registry, restricted support-ticket agent, LangGraph orchestration, execution history and asynchronous human-review jobs. No autonomous business actions.")
Repo = Annotated[WorkflowRepository, Depends(get_repository)]
app.include_router(auth_router)
app.include_router(agent_router)
app.include_router(executions_router)
app.include_router(jobs_router)
install_metrics(app)

@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse(status_code=422, content={"detail": "Invalid request."})


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "flowops-api", "version": VERSION}


@app.get("/ready", tags=["system"])
def ready(repo: Repo):
    try:
        secret()
        if repo.ready():
            return {"status": "ready", "database": "connected"}
    except Exception:
        logger.warning("Database readiness check failed.")
    return JSONResponse(
        status_code=503, content={"status": "not_ready", "database": "unavailable"}
    )


def unavailable() -> HTTPException:
    logger.warning("Workflow persistence operation failed.")
    return HTTPException(status_code=503, detail="Workflow storage is unavailable. Try again later.")


@app.get("/api/v1/workflows", response_model=WorkflowPage, tags=["workflows"])
def list_workflows(
    repo: Repo,
    user: UserDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0, le=1000000)] = 0,
):
    try:
        return repo.list(limit, offset)
    except Exception:
        raise unavailable() from None


@app.post("/api/v1/workflows", response_model=Workflow, status_code=201, tags=["workflows"])
def create_workflow(data: WorkflowCreate, repo: Repo, user: WriterDep):
    try:
        return repo.create(data)
    except Exception:
        raise unavailable() from None


@app.delete("/api/v1/workflows/{workflow_id}", status_code=204, tags=["workflows"])
def delete_workflow(workflow_id: UUID, repo: Repo, user: AdminDep):
    try:
        deleted = repo.delete(workflow_id)
    except Exception:
        raise unavailable() from None
    if not deleted:
        raise HTTPException(status_code=404, detail="Workflow draft not found.")
    return Response(status_code=204)
