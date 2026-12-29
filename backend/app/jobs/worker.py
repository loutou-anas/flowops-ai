"""Celery receives a job UUID only; database transitions fence duplicate deliveries."""
import logging
from uuid import UUID
from celery import Celery
from celery.exceptions import SoftTimeLimitExceeded
from ..agents.providers import get_provider, ProviderUnavailable, ProviderInvalid
from ..executions.graph import run_graph
from .repository import JobRepository

logger = logging.getLogger("flowops.jobs")
celery_app = Celery("flowops", broker="redis://redis:6379/0")
celery_app.conf.update(
    task_serializer="json", accept_content=["json"], result_serializer="json",
    task_ignore_result=True, task_default_queue="flowops_jobs",
    task_acks_late=True, task_reject_on_worker_lost=True,
    worker_prefetch_multiplier=1, task_publish_retry=False,
    broker_connection_timeout=3, broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_connect_timeout":3,"socket_timeout":5,"visibility_timeout":600},
    task_soft_time_limit=145, task_time_limit=165,
    worker_hijack_root_logger=False,
)

def execute_job(job_id: UUID, repo: JobRepository, provider_factory=get_provider):
    row = repo.claim(job_id)
    if row is None:
        return
    trace = []
    result = None
    error = None
    try:
        provider = provider_factory()
        result = run_graph(provider,provider.status(),row["ticket"],trace)
    except (ProviderUnavailable, SoftTimeLimitExceeded):
        error = "Configured provider unavailable or timed out."
    except ProviderInvalid:
        error = "Model returned invalid structured output."
    except Exception:
        logger.warning("Background graph execution failed.")
        error = "Workflow graph execution failed."
    # A cancelled job cannot be finalized by an in-flight worker.
    repo.finish(job_id,trace,result,error)

@celery_app.task(name="flowops.execute_job", ignore_result=True)
def run_job(job_id: str):
    execute_job(UUID(job_id),JobRepository())

def enqueue(job_id: UUID):
    run_job.apply_async(args=[str(job_id)], task_id=str(job_id), retry=False)
