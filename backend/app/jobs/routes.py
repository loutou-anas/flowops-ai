"""Local-only asynchronous jobs with an explicit human-review gate."""
from typing import Annotated
from uuid import UUID
import logging
from fastapi import APIRouter, Depends, HTTPException, Query
from .repository import JobRepository, get_job_repository
from .schemas import JobCreate, JobDetail, JobPage, ReviewRequest, RetryRequest
from .worker import enqueue
from ..auth.security import UserDep, WriterDep, ReviewerDep

router = APIRouter(prefix="/api/v1/jobs", tags=["background jobs and review"])
RepoDep = Annotated[JobRepository, Depends(get_job_repository)]
logger = logging.getLogger("flowops.jobs")

def dbcall(fn, *args):
    try:
        return fn(*args)
    except Exception:
        logger.warning("Job storage operation failed.")
        raise HTTPException(503, "Job storage unavailable. Inspect history before retrying.") from None

def find(repo, job_id):
    row = dbcall(repo.get,job_id)
    if row is None:
        raise HTTPException(404,"Job not found.")
    return row

def publish(repo, row):
    try:
        enqueue(row["id"])
    except Exception:
        logger.warning("Job queue publication failed.")
        dbcall(repo.publish_failure,row["id"])
    return find(repo,row["id"])

def transition(repo, job_id, operation, *args):
    row = dbcall(operation,job_id,*args)
    if row is None:
        find(repo,job_id)
        raise HTTPException(409,"Job state does not allow this operation. Refresh history.")
    return row

@router.post("", response_model=JobDetail, status_code=201)
def submit(data: JobCreate, repo: RepoDep, user: WriterDep):
    row = dbcall(repo.create,data.workflow_id,data.ticket,user.username)
    if row is None:
        raise HTTPException(404,"Workflow draft not found.")
    return publish(repo,row)

@router.get("", response_model=JobPage)
def list_jobs(repo: RepoDep, user: UserDep, limit: Annotated[int,Query(ge=1,le=50)]=10,
              offset: Annotated[int,Query(ge=0,le=1000000)]=0):
    return dbcall(repo.list,limit,offset)

@router.get("/{job_id}", response_model=JobDetail)
def get_job(job_id: UUID, repo: RepoDep, user: UserDep):
    return find(repo,job_id)

@router.post("/{job_id}/review", response_model=JobDetail)
def review_job(job_id: UUID, data: ReviewRequest, repo: RepoDep, user: ReviewerDep):
    transition(repo,job_id,repo.review,data.decision,user.username)
    return find(repo,job_id)

@router.post("/{job_id}/cancel", response_model=JobDetail)
def cancel_job(job_id: UUID, repo: RepoDep, user: WriterDep):
    transition(repo,job_id,repo.cancel,user.username)
    return find(repo,job_id)

@router.post("/{job_id}/retry", response_model=JobDetail, status_code=201)
def retry_job(job_id: UUID, data: RetryRequest, repo: RepoDep, user: WriterDep):
    row = transition(repo,job_id,repo.retry,data.ticket,user.username)
    return publish(repo,row)
