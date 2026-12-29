"""Bounded aggregate-only telemetry; no user, ticket, token or job labels."""
from time import perf_counter
from fastapi import Request, Response
from prometheus_client import CollectorRegistry, Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
from prometheus_client.core import GaugeMetricFamily
from .db import connection

REGISTRY = CollectorRegistry(auto_describe=False)
REQUESTS = Counter("flowops_http_requests_total", "HTTP responses since API restart", ["method", "route", "status"], registry=REGISTRY)
DURATION = Histogram("flowops_http_request_duration_seconds", "HTTP response duration", ["method", "route"], registry=REGISTRY)
STATES = ("queued","running","pending_review","approved","rejected","failed","cancelled")
OUTCOMES = ("not_requested","ok","blocked","missing_order_id","ambiguous_order_id","not_found")

class JobCollector:
    def collect(self):
        available = GaugeMetricFamily("flowops_database_metrics_available", "Database metrics query succeeded")
        try:
            with connection() as conn:
                conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
                conn.execute("SET LOCAL statement_timeout = '3000ms'")
                states = dict((r["status"],r["n"]) for r in conn.execute("SELECT status,count(*) AS n FROM jobs GROUP BY status").fetchall())
                outcomes = dict((r["status"],r["n"]) for r in conn.execute("SELECT result->'tool'->>'status' AS status,count(*) AS n FROM jobs WHERE result IS NOT NULL GROUP BY 1").fetchall())
                latency = conn.execute("SELECT count(*) AS n,COALESCE(sum((result->>'latency_ms')::numeric),0) AS total FROM jobs WHERE result IS NOT NULL").fetchone()
        except Exception:
            available.add_metric([],0)
            yield available
            return
        available.add_metric([],1)
        yield available
        jobs = GaugeMetricFamily("flowops_jobs", "Persisted jobs by current state", labels=["status"])
        for state in STATES:
            jobs.add_metric([state], states.get(state,0))
        yield jobs
        tools = GaugeMetricFamily("flowops_job_tool_outcomes", "Persisted job tool outcomes", labels=["status"])
        for outcome in OUTCOMES:
            tools.add_metric([outcome], outcomes.get(outcome,0))
        yield tools
        count = GaugeMetricFamily("flowops_job_graph_latency_ms_count", "Persisted successful graph result count")
        count.add_metric([],latency["n"])
        yield count
        total = GaugeMetricFamily("flowops_job_graph_latency_ms_sum", "Persisted successful graph latency sum in milliseconds")
        total.add_metric([],float(latency["total"]))
        yield total

REGISTRY.register(JobCollector())

def install_metrics(app):
    @app.middleware("http")
    async def observe(request: Request, call_next):
        start=perf_counter()
        status=500
        try:
            response=await call_next(request)
            status=response.status_code
            response.headers["X-Content-Type-Options"]="nosniff"
            if request.url.path.startswith("/api/"):
                response.headers["Cache-Control"]="no-store"
            return response
        finally:
            method=request.method if request.method in {"GET","POST","DELETE","HEAD","OPTIONS","PUT","PATCH"} else "OTHER"
            route=getattr(request.scope.get("route"),"path","unmatched")
            if route != "/metrics":
                REQUESTS.labels(method,route,str(status)).inc()
                DURATION.labels(method,route).observe(perf_counter()-start)

    @app.get("/metrics",include_in_schema=False)
    def metrics():
        return Response(generate_latest(REGISTRY), media_type=CONTENT_TYPE_LATEST)
