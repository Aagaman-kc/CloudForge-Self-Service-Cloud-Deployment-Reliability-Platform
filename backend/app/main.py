from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from prometheus_client import Counter, CONTENT_TYPE_LATEST, generate_latest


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
    return JSONResponse(
        content={
            "status": "healthy",
            "service": SERVICE_NAME,
            "version": SERVICE_VERSION,
        }
    )



@app.get("/readyz")
def readyz() -> JSONResponse:
    checks = {
        "database": "skipped",
    }
    ready = all(v in ("ok", "skipped") for v in checks.values())
    return JSONResponse(
        content={
            "status": "ready" if ready else "not_ready",
            "checks": checks,
        },
        status_code=200 if ready else 503,
    )


@app.get("/metrics")
def metrics() -> Response:
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )