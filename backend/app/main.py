from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy import text

from app.db import get_engine

SERVICE_NAME = "cloudforge"
SERVICE_VERSION = "1.0.0"

HEALTH_CHECKS_TOTAL = Counter(
    "cloudforge_health_checks_total",
    "Total number of /health requests",
)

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
    checks = {}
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

    # Ready if none of the checks resulted in "error"
    is_ready = "error" not in checks.values()

    if is_ready:
        return JSONResponse(
            content={"status": "ready", "checks": checks},
            status_code=200,
        )
    else:
        return JSONResponse(
            content={"status": "not_ready", "checks": checks},
            status_code=503,
        )


@app.get("/metrics")
def metrics() -> Response:
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )
