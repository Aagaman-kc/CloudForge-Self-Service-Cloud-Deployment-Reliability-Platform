# Note 1 — CloudForge Backend Foundations

> **Purpose:** A structured revision note explaining what we built, why we built it, how the pieces work, and how they connect to the CloudForge roadmap.

## 0. The big picture — what are we building?

CloudForge is a self-service cloud deployment and reliability platform. Eventually, users and automation will use it to register applications, request deployments, inspect health, and manage environments.

For that to happen, CloudForge needs a **backend API**: the communication layer between a client (such as a web interface or script) and the platform's backend logic.

In this first backend slice, we establish the foundation:

1. Create a web application.
2. Expose endpoints that report application health and readiness.
3. Expose metrics for monitoring software.
4. Write automated tests for the expected behaviour.
5. Run quality checks and tests automatically in GitHub Actions.

We start here because a deployment platform must itself be observable and testable before we add more complex deployment features.

---

## 1. Why did we choose FastAPI?

**FastAPI** is the Python web framework we use to build CloudForge's HTTP API.

It provides:

- **Routing:** connect paths such as `/health` to Python functions.
- **Request handling:** receive HTTP requests and process their inputs.
- **Responses:** return JSON and HTTP status codes.
- **Validation:** validate request data using Python type hints and Pydantic.
- **Automatic API documentation:** generate interactive `/docs` and `/redoc` pages.
- **Python ecosystem integration:** works naturally with pytest, type checking, and our backend dependencies.

### FastAPI vs Uvicorn

These components have different responsibilities:

| Component | Responsibility |
|---|---|
| FastAPI | The application: routes, request handling, and response logic |
| Uvicorn | The ASGI server: runs the application and listens for HTTP traffic |

Think of FastAPI as the kitchen and Uvicorn as the front door through which requests arrive. Creating a FastAPI app defines it; running Uvicorn serves it.

**ASGI** means Asynchronous Server Gateway Interface. It is the standard interface between an asynchronous Python application and an ASGI server such as Uvicorn. FastAPI and Uvicorn handle this integration for us.

---

## 2. Project structure — where does each part live?

```text
repository/
├── .github/
│   └── workflows/
│       └── ci.yml              # GitHub Actions workflow
└── backend/
    ├── app/
    │   └── main.py             # FastAPI application and endpoints
    ├── tests/
    │   └── test_health.py      # Automated API tests
    ├── conftest.py             # Pytest setup for imports/fixtures
    └── pyproject.toml          # Project metadata, dependencies, tool config
```

- `app/main.py` defines what the API does.
- `tests/test_health.py` checks the API's behaviour.
- `conftest.py` provides shared pytest setup; here it adjusts Python's import path.
- `pyproject.toml` defines the Python project, dependencies, and tool configuration.
- `.github/workflows/ci.yml` tells GitHub how to install, check, and test the backend.

---

## 3. Dependencies — what did we install and why?

A dependency is a package our project relies on.

| Package | Why we need it |
|---|---|
| `fastapi` | Defines the API, routes, request handling, and responses |
| `uvicorn` | Runs the FastAPI application as an HTTP server |
| `pydantic-settings` | Loads configuration from environment variables, such as `CF_DATABASE_URL` |
| `prometheus-client` | Creates metrics and exposes them in Prometheus format |
| `pytest` | Runs automated tests |
| `httpx` | HTTP client used underneath FastAPI's `TestClient` |
| `ruff` | Lints and formats Python code |
| `mypy` | Checks type annotations and catches type-related problems |

### Why `pyproject.toml` instead of only `requirements.txt`?

A `requirements.txt` file is commonly used to list packages to install. `pyproject.toml` can describe a wider set of project information in one standard configuration file:

- project metadata;
- runtime dependencies;
- optional development dependencies;
- Ruff and mypy configuration;
- build/package configuration.

`requirements.txt` is not wrong or obsolete; it is simply narrower in purpose.

### What does `pip install -e ".[dev]"` mean?

Run this from the `backend/` directory:

```powershell
pip install -e ".[dev]"
```

- `pip install`: ask pip to install a Python package.
- `.`: the project in the current directory, described by its `pyproject.toml`.
- `-e`: editable install. Python uses the source in the working directory, so source edits are available without reinstalling the project each time.
- `[dev]`: also install the optional dependency group named `dev`.

The `dev` group is where development tools such as pytest, Ruff, and mypy can be declared.

---

## 4. Create the FastAPI application

In `backend/app/main.py`, we import what the application needs:

```python
from fastapi import FastAPI, Response
from fastapi.responses import JSONResponse
from prometheus_client import Counter, CONTENT_TYPE_LATEST, generate_latest
```

- `FastAPI`: creates the application.
- `Response`: represents an HTTP response; used for `/metrics`.
- `JSONResponse`: returns JSON with explicit control over response details such as status code.
- `Counter`: defines a Prometheus counter metric.
- `CONTENT_TYPE_LATEST`: provides the Prometheus client's exposition content type.
- `generate_latest`: renders registered metrics in a format Prometheus can scrape.

### 4.1 Service constants

```python
SERVICE_NAME = "cloudforge"
SERVICE_VERSION = "1.0.0"
```

These are module-level constants: values defined once and reused by the application.

Why define them here instead of repeating strings in each endpoint?

- One source of truth for service name and version.
- Multiple endpoints can reuse them.
- Later, configuration can move into `pydantic-settings`, so values can be supplied at deployment time.

For now, hardcoding them is intentional.

### 4.2 Define a Prometheus counter

```python
HEALTH_CHECKS_TOTAL = Counter(
    "cloudforge_health_checks_total",
    "Total number of /health requests",
)
```

A **counter** is a metric that increases over time. It is useful for counting events, such as requests. The `_total` suffix follows the Prometheus naming convention for counters.

Important: declaring the counter does not increment it. To count each health request, the `/health` handler must call:

```python
HEALTH_CHECKS_TOTAL.inc()
```

If `.inc()` is missing, the metric can still appear at `/metrics`, but its value remains zero.

### 4.3 Create the application object

```python
app = FastAPI(
    title="CloudForge API",
    description="Self-service deployment and reliability platform",
    version=SERVICE_VERSION,
)
```

This creates the FastAPI application.

- `title`: displayed API name.
- `description`: short explanation of the API.
- `version`: API version shown in the documentation.

When the server is running, visit:

- `http://localhost:8000/docs` — Swagger UI.
- `http://localhost:8000/redoc` — ReDoc.

FastAPI generates these documentation pages from the app and its route definitions. They are useful for development and demonstrations because someone can inspect and try the API interactively.

---

## 5. Endpoint 1 — `GET /health`

```python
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
```

### What does the decorator do?

`@app.get("/health")` registers the function below it as the handler for HTTP `GET` requests to `/health`.

In plain English: when a client sends `GET /health`, FastAPI runs `health()` and returns its result.

### What does the endpoint return?

```json
{
  "status": "healthy",
  "service": "cloudforge",
  "version": "1.0.0"
}
```

`JSONResponse` returns JSON and allows us to explicitly control response details, including status codes. Returning a plain Python dictionary is also valid in FastAPI; we use `JSONResponse` here to learn the explicit response pattern.

`-> JSONResponse` is a **return type hint**. It communicates the expected return type to readers and static type-checking tools such as mypy.

### What is a health check?

A health endpoint answers:

**Is the application process responding?**

This is a simple liveness-style check. It should not become a complicated dependency check; dependency readiness belongs in `/readyz`.

---

## 6. Endpoint 2 — `GET /readyz`

Readiness answers a different question:

**Is this application instance ready to receive normal traffic?**

Current implementation:

```python
@app.get("/readyz")
def readyz() -> JSONResponse:
    checks = {
        "database": "skipped",
    }

    is_ready = True
    for status in checks.values():
        if status not in ("ok", "skipped"):
            is_ready = False
            break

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
```

### Understand the checks dictionary

```python
checks = {
    "database": "skipped",
}
```

PostgreSQL is not connected yet, so the database check is marked as `skipped`. Later, when PostgreSQL is integrated, this placeholder will be replaced with a real database connectivity check.

### Understand the readiness decision

The loop checks every status:

```python
for status in checks.values():
    if status not in ("ok", "skipped"):
        is_ready = False
        break
```

For now:

- `"ok"` means the check passed.
- `"skipped"` means the check is intentionally not implemented yet.
- Any other value means the check failed and the instance is not ready.

The current endpoint returns ready because its only check is intentionally skipped.

### Why HTTP 200 and 503?

| Status | Meaning |
|---|---|
| `200 OK` | The instance is ready to receive traffic |
| `503 Service Unavailable` | The instance is not ready to receive traffic |

The HTTP status matters because Kubernetes readiness probes use the probe result—not the JSON text—to decide whether a Pod is Ready.

### Liveness vs readiness

| `/health` — liveness-style | `/readyz` — readiness |
|---|---|
| Is the process responding? | Can this instance serve normal requests now? |
| Should be simple | Can check dependencies such as PostgreSQL |
| Failure can indicate a stuck/unhealthy process | Failure means traffic should not be sent to this instance |

Example: the API process can still be running while PostgreSQL is unavailable. Liveness can succeed while readiness fails.

**Kubernetes connection:** A Pod can be running but not Ready. Kubernetes uses readiness probe results to decide whether the Pod should receive Service traffic.

---

## 7. Endpoint 3 — `GET /metrics`

```python
@app.get("/metrics")
def metrics() -> Response:
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )
```

### Why do we need metrics?

CloudForge is a deployment and reliability platform. We need numerical measurements to understand how services behave. Examples include request counts, latency, error counts, and resource usage.

The `prometheus-client` package lets our application define metrics and expose them for collection.

### What does `generate_latest()` do?

It gathers registered metrics and renders them in Prometheus exposition format. Output can include lines like:

```text
# HELP cloudforge_health_checks_total Total number of /health requests
# TYPE cloudforge_health_checks_total counter
cloudforge_health_checks_total 3.0
```

Exact output can vary with the client version.

### Prometheus vs Grafana

1. Our application exposes `/metrics`.
2. Prometheus periodically scrapes that endpoint.
3. Prometheus stores metric samples as time-series data.
4. Grafana queries Prometheus and visualizes the data in dashboards.

Prometheus collects and stores metrics. Grafana is primarily the visualization and dashboard layer.

**Important:** Creating `/metrics` does not automatically install or configure Prometheus or Grafana. It only makes metrics available for a monitoring system to collect later.

---

## 8. How the endpoints fit together

```text
                  CloudForge FastAPI
                         |
          +--------------+--------------+
          |              |              |
          v              v              v
       /health         /readyz        /metrics
          |              |              |
          v              v              v
   Is process alive?  Ready for       Expose numerical
                      traffic?         measurements
          |              |              |
          v              v              v
   Liveness-style    Kubernetes      Prometheus scrapes
   monitoring        readiness       and stores metrics
                                     |
                                     v
                                  Grafana
                                  dashboards
```

Remember:

- `/health`: process health.
- `/readyz`: ability to serve traffic.
- `/metrics`: measurements for monitoring.

---

## 9. Test the API — why pytest?

We do not want to discover basic endpoint bugs only after deployment. Automated tests verify expected behaviour whenever code changes.

A test generally follows this pattern:

1. Arrange setup.
2. Act by calling the code.
3. Assert that the result matches expectations.

### 9.1 FastAPI's `TestClient`

```python
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
```

`TestClient` lets tests send HTTP-style requests to the FastAPI app in-process. For these tests, we do not need to start Uvicorn or bind a network port.

It uses HTTPX underneath, which is why `httpx` is included in the test dependencies.

### 9.2 The six tests

| Test | What it verifies |
|---|---|
| `test_health_returns_200` | `/health` responds successfully |
| `test_health_returns_expected_json` | The health response has the expected service contract |
| `test_readyz_returns_200_when_checks_pass` | `/readyz` returns HTTP 200 when checks pass or are skipped |
| `test_readyz_includes_checks_object` | The response includes `checks` and a database entry |
| `test_metrics_exposes_health_counter` | `/metrics` includes the health counter metric |
| `test_metrics_content_type_is_prometheus` | The metrics response has a text content type |

### 9.3 What is an assertion?

```python
assert response.status_code == 200
```

An assertion states what must be true for the test to pass. If the condition is false, pytest marks the test as failed.

This test:

```python
assert response.json() == {
    "status": "healthy",
    "service": "cloudforge",
    "version": "1.0.0",
}
```

checks the response contract: the exact JSON structure and values expected from `/health`.

### 9.4 What do these tests not cover?

These are fast, isolated API tests. They do not connect to PostgreSQL, test a real Kubernetes cluster, test an external network dependency, or prove Prometheus is scraping successfully. Those require additional integration or deployment tests later.

---

## 10. Why `backend/conftest.py` exists

The file contains:

```python
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
```

The test imports:

```python
from app.main import app
```

Python must be able to locate the `app` package. This code adds the `backend/` directory to the beginning of Python's module search path.

Breakdown:

- `sys`: provides access to Python runtime settings, including `sys.path`.
- `Path`: makes filesystem paths easier to work with.
- `__file__`: path of the current `conftest.py` file.
- `Path(__file__).parent`: the directory containing `conftest.py`, which is `backend/`.
- `sys.path.insert(0, ...)`: puts that directory at the beginning of Python's import search path.

This helps Python resolve `app.main` when pytest imports the tests.

**Precision note:** This is a project-specific import-path workaround. It helps with the project layout and test invocation used here; it is not a universal guarantee for every pytest configuration. Installing the package or configuring pytest/package discovery can also solve import-path issues.

---

## 11. Why `pyproject.toml`?

`pyproject.toml` is the central Python project configuration file for this backend. It can define:

- project name and version;
- Python version requirements;
- runtime dependencies;
- optional development dependencies such as `[dev]`;
- Ruff lint and format settings;
- mypy type-checking settings;
- build-system configuration.

The benefit is consistency: local development and CI can install and check the same project configuration.

### The tools have different jobs

| Tool | Main question |
|---|---|
| Ruff lint (`ruff check`) | Are there code-quality issues Ruff can detect? |
| Ruff format (`ruff format`) | Does the code follow the configured formatting? |
| mypy (`mypy app`) | Are the checked parts of the code consistent with their type annotations? |
| pytest (`pytest`) | Does the application behave as the tests expect? |

Passing one tool does not make the others unnecessary.

---

## 12. GitHub Actions — automate checks with CI

**CI** means Continuous Integration. Here, GitHub Actions automatically installs dependencies and runs quality checks and tests when code is pushed to `main` or a pull request targets `main`.

Workflow location:

```text
.github/workflows/ci.yml
```

The workflow:

```yaml
name: CI

on:
  push:
    branches: [main]
  pull_request:
    branches: [main]

jobs:
  test:
    runs-on: ubuntu-latest
    defaults:
      run:
        working-directory: backend
    steps:
      - uses: actions/checkout@v4

      - name: Set up Python 3.12
        uses: actions/setup-python@v5
        with:
          python-version: "3.12"
          cache: pip

      - name: Install dependencies
        run: pip install -e ".[dev]"

      - name: Lint with Ruff
        run: ruff check .

      - name: Format check with Ruff
        run: ruff format --check .

      - name: Type check with mypy
        run: mypy app

      - name: Run tests
        run: pytest -v
```

### What does each step do?

| Step | Purpose |
|---|---|
| `actions/checkout@v4` | Checks out the repository so the runner has the source code |
| `actions/setup-python@v5` | Sets up the requested Python version |
| `cache: pip` | Caches pip data to speed up later runs |
| `pip install -e ".[dev]"` | Installs the backend project and development dependencies |
| `ruff check .` | Runs lint checks |
| `ruff format --check .` | Checks formatting without changing files |
| `mypy app` | Runs static type checking on the app package |
| `pytest -v` | Runs automated tests and prints verbose results |

### Why separate the checks into separate steps?

If all checks are combined into one command, a failure can be harder to identify. Separate steps make the failing check visible in GitHub Actions: lint, formatting, type checking, or tests.

### What does `working-directory: backend` do?

It makes each `run` command execute from `backend/`. Therefore `pip install -e ".[dev]"` installs the backend project, not the repository root.

The workflow file itself remains at the repository root under `.github/workflows/`.

---

## 13. Run and verify locally

Run these commands from the appropriate directory.

### Install dependencies

```powershell
cd backend
python -m pip install -e ".[dev]"
```

### Run tests

```powershell
pytest -v
```

Expected result: all six tests pass.

### Run quality checks

```powershell
ruff check .
ruff format --check .
mypy app
```

Each command should finish without reporting a failure.

### Start the API

```powershell
uvicorn app.main:app --reload
```

Read this as:

- `uvicorn`: start the ASGI server.
- `app.main`: import the `main` module inside the `app` package.
- `:app`: use the variable named `app` inside that module.
- `--reload`: restart the development server when source files change.

### Try the endpoints

Open these in a browser:

```text
http://localhost:8000/health
http://localhost:8000/readyz
http://localhost:8000/metrics
http://localhost:8000/docs
```

Or use PowerShell:

```powershell
Invoke-RestMethod http://localhost:8000/health
Invoke-RestMethod http://localhost:8000/readyz
Invoke-WebRequest http://localhost:8000/metrics
```

Stop the development server with `Ctrl+C`.

---

## 14. Implementation reminders — check before moving on

1. **Increment the counter.** Declaring `Counter(...)` registers the metric, but `/health` must call `HEALTH_CHECKS_TOTAL.inc()` if it is intended to count health requests.
2. **Keep one `/readyz` route.** The learning material showed an earlier alternative and then a final implementation. Do not leave two active functions registered for the same route; keep one clear implementation.
3. **Remove accidental quote markers.** The triple-quoted fragment around the earlier `/readyz` example was pasted explanatory material, not something that should wrap the final route in `main.py`.
4. **Database is not checked yet.** `"database": "skipped"` is temporary. Replace it with a real database connectivity check when PostgreSQL is integrated.
5. **Metrics exposure is not metrics collection.** `/metrics` makes metrics available; Prometheus still needs to be configured to scrape the endpoint.
6. **These tests are not a live deployment test.** `TestClient` tests the app in-process. Later, add container- and Kubernetes-level checks.

---

## 15. How this connects to the CloudForge roadmap

| What we built now | Why it matters later |
|---|---|
| FastAPI application | Foundation for CloudForge's self-service API |
| `/health` | Can be used as a liveness-style check |
| `/readyz` | Can be configured as a Kubernetes readiness probe |
| `/metrics` | Gives Prometheus an endpoint to scrape |
| Prometheus counter | Introduces application-level observability |
| pytest tests | Protect endpoint behaviour as features are added |
| Ruff and mypy | Catch style and type problems early |
| GitHub Actions CI | Runs repeatable checks on pushes and pull requests |
| `pydantic-settings` dependency | Prepares the backend for environment-based configuration |

The next backend work builds on this foundation—for example, adding configuration and connecting PostgreSQL so readiness can perform a real database check.

---

## 16. Quick recall — test yourself

Try answering without looking back:

1. Why FastAPI for CloudForge? (short version)
Because CloudForge's backend is a coordinator, not a feature.

The backend will talk to five external systems on every request:

Kubernetes API — to watch rollout status

Git — to commit desired state

Prometheus — to query SLO metrics

Postgres — to record deployments and events

GitHub — to receive PR webhooks

Python has first-class, well-maintained clients for all five. FastAPI gives us:

Routing + validation (Pydantic schemas = request/response contracts)

Async (needed to call 5 external APIs concurrently without blocking)

Auto OpenAPI docs at /docs (a live demo asset — hiring managers click through it)

The one-line pitch: FastAPI is the smallest amount of code to build an API that orchestrates many other systems, in the language with the best libraries for those systems.

2. What will the backend do? (short version)
It's the control plane. It never touches the cluster directly.

Job	What it does
Accept	HTTP API + Jinja/HTMX UI + GitHub webhooks
Validate & gate	Security check, budget check, error-budget check → 409 if any fail
Write desired state to Git	Commit Helm-rendered manifests to gitops/envs/...
Watch results	Query Prometheus for SLOs, query K8s for rollout status
Record everything	Every mutation writes an events row (audit trail by construction)
Plus a background reconciler loop (in-process, not a separate worker) that:

Samples SLOs every minute

Sweeps TTL'd preview environments every 10 minutes

Detects drift between Git and cluster

The architectural rule (the whole point):

The API commits to Git; ArgoCD converges the cluster. The API does not kubectl apply. Every deploy is reviewable, revertable, auditable by construction.
3. What is the difference between FastAPI and Uvicorn?
4. What happens when a client sends `GET /health`?
5. What does `@app.get("/health")` do?
6. What is the difference between liveness and readiness?
7. Why can `/health` succeed while `/readyz` fails?
8. Why does Kubernetes care about the readiness HTTP status?
9. What is a Prometheus counter, and what does `.inc()` do?
10. What is the difference between Prometheus and Grafana?
11. Why use `TestClient` instead of starting Uvicorn for every unit test?
12. What does `assert` do in pytest?
13. Why does `conftest.py` add `backend/` to `sys.path`?
14. What does `pip install -e ".[dev]"` mean?
15. What is the difference between Ruff, mypy, and pytest?
16. What does GitHub Actions CI automate?
17. Why are CI checks separate steps?
18. What must change before `/readyz` checks a real PostgreSQL database?

### Short answers

1. It provides the HTTP interface for clients and automation to interact with CloudForge.
2. It provides routing, validation, JSON responses, and generated API documentation in Python.
3. FastAPI is the application; Uvicorn runs it and listens for requests.
4. Uvicorn receives the request, FastAPI finds the route, the handler runs, and a response is returned.
5. It registers the function as the handler for GET requests to that path.
6. Liveness asks whether the process responds; readiness asks whether it should receive traffic.
7. The process can be alive even when a dependency needed to serve requests is unavailable.
8. The probe uses the HTTP result to determine whether the Pod is Ready.
9. A counter is an increasing metric; `.inc()` increments it.
10. Prometheus scrapes and stores metrics; Grafana queries and visualizes them.
11. It exercises the app in-process without a separate server process or network port.
12. It fails the test if the expected condition is false.
13. It helps Python find the `app` package when pytest imports the tests.
14. Install the current project in editable mode and include its optional `dev` dependencies.
15. Ruff checks lint/format, mypy checks types, and pytest runs behavioural tests.
16. It automatically installs dependencies and runs checks on repository events.
17. Separate steps make the failing check easier to identify.
18. Replace `"skipped"` with a real database connectivity check and test success and failure cases.

---

## 17. One-minute summary

CloudForge needs a backend API so users and automation can interact with the platform. We chose FastAPI to define HTTP routes, validate inputs, return responses, and generate API documentation. Uvicorn runs the app and listens for requests.

We created `/health` to report whether the process is responding, `/readyz` to report whether the instance should receive traffic, and `/metrics` to expose Prometheus metrics. We added pytest tests to protect endpoint behaviour, `conftest.py` to help Python resolve the app import, and `pyproject.toml` to centralize project and tool configuration. Finally, GitHub Actions runs Ruff, mypy, and pytest automatically so problems are caught before changes are merged.

**Core mental model:** Build the API → expose health and metrics → test its behaviour → automate the checks with CI.
