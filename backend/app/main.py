import os
import time

import httpx
from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from sqlalchemy import text
from collections.abc import Awaitable, Callable

from app.db import get_engine
from app.metrics import (
    HEALTH_CHECKS_TOTAL,
    HTTP_REQUEST_DURATION,
    HTTP_REQUESTS_TOTAL,
)

SERVICE_NAME = "cloudforge"
SERVICE_VERSION = "1.0.0"

# --- SLO configuration ---
PROMETHEUS_URL = os.getenv(
    "CF_PROMETHEUS_URL",
    "http://kube-prometheus-stack-prometheus.monitoring.svc.cluster.local:9090",
)
SLO_TARGET = 0.995
ERROR_BUDGET_THRESHOLD_PCT = 10.0


app = FastAPI(
    title="CloudForge API",
    description="Self-service deployment and reliability platform",
    version=SERVICE_VERSION,
)


@app.get("/health")
def health() -> JSONResponse:
    HEALTH_CHECKS_TOTAL.inc()
    return JSONResponse(
        content={
            "status": "healthy",
            "service": SERVICE_NAME,
            "version": SERVICE_VERSION,
        }
    )


@app.get("/readyz")
def readyz() -> JSONResponse:
    checks: dict[str, str] = {}
    engine = get_engine()

    if engine is None:
        checks["database"] = "skipped"
    else:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            checks["database"] = "ok"
        except Exception:
            checks["database"] = "error"

    is_ready = "error" not in checks.values()

    return JSONResponse(
        content={
            "status": "ready" if is_ready else "not_ready",
            "checks": checks,
        },
        status_code=200 if is_ready else 503,
    )


@app.get("/metrics")
def metrics() -> Response:
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )


@app.middleware("http")
async def record_http_metrics(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """Record every HTTP request with status class + latency."""
    start = time.time()
    response = await call_next(request)
    duration = time.time() - start

    status_class = f"{response.status_code // 100}xx"

    HTTP_REQUESTS_TOTAL.labels(
        status_class=status_class,
        method=request.method,
        path=request.url.path,
    ).inc()

    HTTP_REQUEST_DURATION.labels(
        method=request.method,
        path=request.url.path,
    ).observe(duration)

    return response


@app.get("/fail")
def fail(enabled: bool = False) -> JSONResponse:
    """Returns 200 normally, 500 when ?enabled=true."""
    if enabled:
        return JSONResponse(content={"error": "simulated failure"}, status_code=500)
    return JSONResponse(content={"ok": True})


@app.get("/chaos/fail-mode")
def get_fail_mode() -> JSONResponse:
    """Reports the demo mode. Always 'query-param' now."""
    return JSONResponse(
        content={
            "mode": "query-param",
            "usage": "GET /fail?enabled=true returns 500",
        }
    )


# ---------- SLO release gate ----------


async def _query_prometheus(query: str) -> float:
    """Run an instant PromQL query and return the scalar value."""
    async with httpx.AsyncClient() as client:
        r = await client.get(
            f"{PROMETHEUS_URL}/api/v1/query",
            params={"query": query},
            timeout=5.0,
        )
        r.raise_for_status()
        result = r.json()["data"]["result"]
        if not result:
            return 0.0
        return float(result[0]["value"][1])


@app.post("/deploy")
async def deploy(force: bool = False, reason: str = "") -> JSONResponse:
    """SLO release gate.

    Queries Prometheus for the current error rate, computes the remaining
    error budget, and either allows or blocks the deploy.

    Returns:
        200 - deploy allowed
        409 - error budget exhausted (unless force=true with reason)
        503 - Prometheus unreachable
    """
    error_rate_query = (
        'sum(rate(cloudforge_http_requests_total{status_class="5xx"}[5m])) '
        "/ sum(rate(cloudforge_http_requests_total[5m]))"
    )
    try:
        error_rate = await _query_prometheus(error_rate_query)
    except Exception as exc:
        return JSONResponse(
            status_code=503,
            content={"error": "prometheus_unavailable", "detail": str(exc)},
        )

    if error_rate != error_rate:  # NaN check
        error_rate = 0.0

    allowed_error_rate = 1.0 - SLO_TARGET
    used_fraction = error_rate / allowed_error_rate if allowed_error_rate > 0 else 0.0
    budget_remaining_pct = max(0.0, (1.0 - used_fraction) * 100.0)

    if budget_remaining_pct < ERROR_BUDGET_THRESHOLD_PCT:
        if force and reason:
            return JSONResponse(
                status_code=200,
                content={
                    "status": "deploy_allowed_forced",
                    "reason": reason,
                    "budget_remaining_pct": round(budget_remaining_pct, 2),
                    "current_error_rate": round(error_rate, 6),
                },
            )
        return JSONResponse(
            status_code=409,
            content={
                "error": "error_budget_exhausted",
                "reason": (
                    f"Error budget at {budget_remaining_pct:.1f}%, "
                    f"below threshold {ERROR_BUDGET_THRESHOLD_PCT}%"
                ),
                "budget_remaining_pct": round(budget_remaining_pct, 2),
                "current_error_rate": round(error_rate, 6),
                "current_slo_target": SLO_TARGET,
            },
        )

    return JSONResponse(
        status_code=200,
        content={
            "status": "deploy_allowed",
            "budget_remaining_pct": round(budget_remaining_pct, 2),
            "current_error_rate": round(error_rate, 6),
        },
    )
