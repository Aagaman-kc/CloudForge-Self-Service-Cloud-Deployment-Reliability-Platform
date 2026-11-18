import asyncio
import os

from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest

SERVICE_NAME = "sample-app"

REQUESTS_TOTAL = Counter(
    "sample_app_requests_total",
    "Total HTTP requests handled by sample-app",
    ["path"],
)

FAIL_MODE = os.getenv("FAIL_MODE", "false").lower() == "true"

app = FastAPI(title="CloudForge Sample App")

@app.get("/")
def root()->JSONResponse:
    REQUESTS_TOTAL.labels(path="/").inc()
    return JSONResponse(
        content={"service": SERVICE_NAME, "message": "hello from cloudforge"}
    )


@app.get("/health")
def health() -> JSONResponse:
    return JSONResponse(content={"status": "healthy", "service": SERVICE_NAME})


@app.get("/readyz")
def readyz() -> JSONResponse:
    return JSONResponse(content={"status": "ready", "checks": {}})


@app.get("/metrics")
def metrics() -> Response:
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)


@app.get("/slow")
async def slow() -> JSONResponse:
    REQUESTS_TOTAL.labels(path="/slow").inc()
    await asyncio.sleep(0.2)
    return JSONResponse(content={"delay_ms": 200})


@app.get("/fail")
def fail() -> JSONResponse:
    REQUESTS_TOTAL.labels(path="/fail").inc()
    if FAIL_MODE:
        return JSONResponse(content={"error": "simulated failure"}, status_code=500)
    return JSONResponse(content={"ok": True})