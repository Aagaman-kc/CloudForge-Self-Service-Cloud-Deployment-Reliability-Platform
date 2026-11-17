
# Note 2 — CloudForge: PostgreSQL, Docker, and Integration Testing

> **Goal:** Understand how CloudForge evolves from a basic FastAPI application into a containerized backend that communicates with a real PostgreSQL database.
>
> **Learning approach:** Each section explains:
> 1. What are we adding?
> 2. Why do we need it?
> 3. How does it work?
> 4. How does it connect to the next component?

---

# 1. Start with the Big Picture

In Note 1, we created a basic FastAPI application with three endpoints:

| Endpoint | Responsibility |
|---|---|
| `/health` | Checks whether the API process responds. |
| `/readyz` | Checks whether the API is ready to receive traffic. |
| `/metrics` | Exposes application metrics for Prometheus. |

However, there was one important limitation: the database check was only a placeholder.

```python
checks = {
    "database": "skipped",
}
```

The API was not actually communicating with PostgreSQL.

In this lesson, we connect all the pieces.

### What we will build

1. Add SQLAlchemy and Psycopg.
2. Load database configuration from environment variables.
3. Create a database engine lazily.
4. Make `/readyz` execute a real database query.
5. Package the API into a Docker image.
6. Run FastAPI and PostgreSQL together using Docker Compose.
7. Write unit tests and a real database integration test.
8. Run code quality checks and tests through CI.
9. Commit and push the completed work.

## 1.1 Architecture After This Lesson

```text
                  Developer / Client
                          |
                          | HTTP Request
                          v
                +--------------------+
                |    FastAPI API     |
                |                    |
                |  /health           |
                |  /readyz           |
                |  /metrics          |
                +---------+----------+
                          |
                          | /readyz asks:
                          | "Can I reach PostgreSQL?"
                          v
                +--------------------+
                |  SQLAlchemy Engine |
                |                    |
                | Connection pooling |
                | Connection manager |
                +---------+----------+
                          |
                          | PostgreSQL driver
                          | Psycopg
                          v
                +--------------------+
                |    PostgreSQL      |
                |                    |
                |    Database        |
                +--------------------+

                 Docker Compose
                       |
             +---------+---------+
             |                   |
             v                   v
       API Container       PostgreSQL Container
             |                   |
             +-------------------+
                  Docker Network

       Pytest verifies application behaviour.
       GitHub Actions verifies committed code.
```

Keep this main idea in mind:

- FastAPI handles HTTP requests.
- SQLAlchemy manages database access.
- Psycopg communicates with PostgreSQL.
- Docker packages and runs services.
- Docker Compose connects multiple containers.
- Pytest verifies application behaviour.
- GitHub Actions automates code verification.

---

# 2. Add Database Dependencies

## 2.1 What are SQLAlchemy and Psycopg?

We need two important Python packages.

| Package | Responsibility |
|---|---|
| `sqlalchemy` | Python database toolkit. Creates engines, manages connections, and executes SQL. |
| `psycopg[binary]` | PostgreSQL driver. Communicates with a PostgreSQL server. |

They are not the same thing.

Think of the connection like this:

```text
       FastAPI Application
                |
                v
          SQLAlchemy
       "Manage connections"
                |
                v
            Psycopg
     "Speak PostgreSQL protocol"
                |
                v
           PostgreSQL
```

SQLAlchemy is the higher-level database toolkit.

Psycopg is the driver that allows Python to communicate with PostgreSQL.

## 2.2 Update backend/pyproject.toml

Replace the existing file with:

```toml
[project]
name = "cloudforge-backend"
version = "0.1.0"
description = "CloudForge control plane API"
requires-python = ">=3.12"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.32",
    "pydantic-settings>=2.6",
    "prometheus-client>=0.21",
    "sqlalchemy>=2.0",
    "psycopg[binary]>=3.2",
]

[project.optional-dependencies]
dev = [
    "pytest>=8.3",
    "httpx>=0.27",
    "ruff>=0.7",
    "mypy>=1.13",
]

[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
include = ["app*"]

[tool.ruff]
line-length = 100
target-version = "py312"

[tool.ruff.lint]
select = ["E", "F", "I", "B", "UP", "S", "RUF"]
ignore = ["S101"]

[tool.mypy]
python_version = "3.12"
strict = true

[tool.pytest.ini_options]
testpaths = ["tests"]
filterwarnings = ["ignore::DeprecationWarning"]
markers = [
    "integration: requires external services",
]
```

### What changed?

**A. Database dependencies**

```toml
"sqlalchemy>=2.0",
"psycopg[binary]>=3.2",
```

These install SQLAlchemy and the PostgreSQL driver.

**B. Build system**

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"
```

This tells Python packaging tools how to build and install our project.

- `setuptools` is the build backend.
- `wheel` provides wheel-package support.
- `build-backend` identifies the tool performing the build.

**C. Package discovery**

```toml
[tool.setuptools.packages.find]
include = ["app*"]
```

This tells setuptools to discover Python packages whose names begin with `app`.

**D. Integration test marker**

```toml
markers = [
    "integration: requires external services",
]
```

This allows us to identify tests requiring external services such as PostgreSQL.

## 2.3 Reinstall the Project

Open PowerShell.

Navigate to the backend directory:

```powershell
cd C:\projects\CloudForge\backend
```

Activate your virtual environment if necessary:

```powershell
.venv\Scripts\Activate.ps1
```

Install the updated project:

```powershell
pip install -e ".[dev]"
```

Understand the command:

| Part | Meaning |
|---|---|
| `.` | Current project directory |
| `-e` | Editable installation |
| `[dev]` | Install optional development dependencies |

Verify installation:

```powershell
pip show sqlalchemy
pip show psycopg
```

---

# 3. Add Application Configuration

**File:** `backend/app/config.py`

## 3.1 Why Do We Need Configuration?

Our application needs to know how to connect to PostgreSQL.

We could write the database URL directly in Python code, but that would be a bad practice.

Problems:

- Different environments use different database addresses.
- Database passwords should not be committed to Git.
- Local development and production require different configurations.
- Tests should be able to run without PostgreSQL.

Instead, we read configuration from environment variables.

An environment variable is a value supplied to a running process by its environment.

Example:

```text
CF_DATABASE_URL=postgresql+psycopg://cloudforge:password@localhost:5432/cloudforge
```

## 3.2 Create backend/app/config.py

```python
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CF_",
        extra="ignore",
    )

    service_name: str = "cloudforge"
    service_version: str = "1.0.0"
    database_url: str | None = None


settings = Settings()
```

## 3.3 Understand the Code

### Import settings tools

```python
from pydantic_settings import BaseSettings, SettingsConfigDict
```

`BaseSettings` creates a settings class that can read environment variables.

`SettingsConfigDict` configures how the class reads configuration.

### Create the settings class

```python
class Settings(BaseSettings):
```

This class describes the configuration CloudForge understands.

### Set the environment prefix

```python
model_config = SettingsConfigDict(
    env_prefix="CF_",
    extra="ignore",
)
```

`env_prefix="CF_"` means our environment variables use the `CF_` prefix.

| Python setting | Environment variable |
|---|---|
| `database_url` | `CF_DATABASE_URL` |
| `service_name` | `CF_SERVICE_NAME` |
| `service_version` | `CF_SERVICE_VERSION` |

This keeps CloudForge's configuration separate from unrelated environment variables.

### Define settings

```python
service_name: str = "cloudforge"
service_version: str = "1.0.0"
database_url: str | None = None
```

The important line:

```python
database_url: str | None = None
```

It means:

- `str`: the database URL can be a string.
- `None`: the database URL can be absent.
- `= None`: no database URL is configured by default.

We now have two operating modes.

| Situation | database_url | Behaviour |
|---|---|---|
| Unit tests without database | `None` | Skip database check |
| Docker Compose with PostgreSQL | Database URL | Perform real database check |

### Create the settings object

```python
settings = Settings()
```

This creates one settings object when the module is imported.

Other application modules can import and use it.

## 3.4 Configuration Flow

```text
       Environment Variable
                 |
                 v
          CF_DATABASE_URL
                 |
                 v
          Pydantic Settings
                 |
                 v
       settings.database_url
                 |
                 v
        Database Connection Code
```

---

# 4. Create the Database Engine

**File:** `backend/app/db.py`

## 4.1 What Is a Database Engine?

In SQLAlchemy, an Engine is the central object responsible for database connectivity.

It knows how to:

- Create database connections.
- Manage connection pooling.
- Communicate through the configured database driver.
- Execute SQL using database connections.

The engine is not PostgreSQL itself.

It is the Python-side object used to connect to PostgreSQL.

## 4.2 Create backend/app/db.py

```python
from sqlalchemy import Engine, create_engine

from app.config import settings

_engine: Engine | None = None


def get_engine() -> Engine | None:
    """Return the shared engine, creating it on first call.

    Returns None when no database URL is configured.
    """
    global _engine

    if _engine is None and settings.database_url is not None:
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
        )

    return _engine
```

## 4.3 Understand the Code

### Imports

```python
from sqlalchemy import Engine, create_engine
from app.config import settings
```

- `Engine` is the SQLAlchemy engine type.
- `create_engine` creates a database engine.
- `settings` provides the configured database URL.

### Start without an engine

```python
_engine: Engine | None = None
```

Initially, no engine exists.

The variable can contain either:

- An SQLAlchemy Engine.
- `None`.

### Define the function

```python
def get_engine() -> Engine | None:
```

The function returns:

- An Engine if database configuration exists.
- None if database configuration is absent.

### Use the global variable

```python
global _engine
```

This tells Python that the function uses the module-level `_engine`.

### Create the engine only when necessary

```python
if _engine is None and settings.database_url is not None:
```

Both conditions must be true:

1. We have not created an engine.
2. A database URL exists.

Then:

```python
_engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
)
```

SQLAlchemy creates the engine using our database URL.

Finally:

```python
return _engine
```

The next call reuses the existing engine.

## 4.4 What Is Lazy Creation?

Lazy creation means waiting until a resource is needed before creating it.

Our application should be importable even when PostgreSQL is unavailable.

```text
        Application Starts
                |
                v
          Modules Import
                |
                v
          _engine = None
                |
                v
        No Database Connection
                |
                v
           /readyz Called
                |
                v
            get_engine()
                |
          +-----+------+
          |            |
          v            v
       No URL        URL Exists
          |            |
          v            v
       Return       Create Engine
        None        or Reuse It
```

### Important distinction

`create_engine()` normally creates the Engine and configures its connection pool.

It does not immediately open a database connection.

The actual connection is opened when code requests one:

```python
engine.connect()
```

This is important because unit tests should not need PostgreSQL just to import the application.

## 4.5 Why pool_pre_ping=True?

```python
pool_pre_ping=True
```

SQLAlchemy uses a connection pool to reuse database connections.

Imagine:

1. The API connects to PostgreSQL.
2. PostgreSQL restarts.
3. The pool still contains a connection that was previously open.
4. The application attempts to reuse it.

`pool_pre_ping=True` checks pooled connections before handing them out.

If a connection is stale, SQLAlchemy can discard it and establish a fresh one.

This helps during database restarts.

---

# 5. Connect /readyz to PostgreSQL

**File:** `backend/app/main.py`

This is the central change in this lesson.

Previously, `/readyz` used a placeholder:

```python
checks = {
    "database": "skipped",
}
```

Now it will execute a real database query.

## 5.1 Add Imports

Add these imports to the existing `main.py`:

```python
from sqlalchemy import text

from app.db import get_engine
```

Keep the other imports and endpoints from Note 1.

Do not replace your existing `/health` and `/metrics` implementations.

## 5.2 Replace the Existing /readyz Function

```python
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

    ready = all(
        value in ("ok", "skipped")
        for value in checks.values()
    )

    return JSONResponse(
        content={
            "status": "ready" if ready else "not_ready",
            "checks": checks,
        },
        status_code=200 if ready else 503,
    )
```

## 5.3 Understand the Complete Flow

### Step 1 — Create the checks dictionary

```python
checks: dict[str, str] = {}
```

This dictionary stores dependency check results.

### Step 2 — Get the database engine

```python
engine = get_engine()
```

Two possible results:

- `None`: no database URL exists.
- `Engine`: database configuration exists.

### Step 3 — Handle missing configuration

```python
if engine is None:
    checks["database"] = "skipped"
```

This is our unit-test mode.

No database URL exists, so we do not attempt a database connection.

### Step 4 — Execute a real query

```python
with engine.connect() as conn:
    conn.execute(text("SELECT 1"))
```

Breakdown:

| Code | Meaning |
|---|---|
| `engine.connect()` | Requests a database connection |
| `with` | Manages connection lifetime |
| `conn` | Database connection object |
| `text("SELECT 1")` | Creates a SQL expression |
| `conn.execute(...)` | Sends the query to PostgreSQL |

`SELECT 1` is a tiny SQL query.

It does not read or modify application data.

It proves that PostgreSQL accepts the connection and successfully executes a query.

### Step 5 — Record success or failure

Success:

```python
checks["database"] = "ok"
```

Failure:

```python
except Exception:
    checks["database"] = "error"
```

If the connection or query fails, the database check is marked as failed.

In production, consider logging the exception while avoiding the exposure of database credentials.

### Step 6 — Calculate readiness

```python
ready = all(
    value in ("ok", "skipped")
    for value in checks.values()
)
```

`all()` returns True only when every check meets the condition.

- `ok` is accepted.
- `skipped` is accepted in this lesson's optional-database mode.
- `error` is not accepted.

### Step 7 — Return the HTTP response

```python
status_code=200 if ready else 503
```

- Ready → HTTP 200.
- Not ready → HTTP 503.

## 5.4 Three Possible Outcomes

### Mode 1 — No Database URL

```json
{
  "status": "ready",
  "checks": {
    "database": "skipped"
  }
}
```

HTTP status: `200 OK`

This keeps unit tests independent of PostgreSQL.

### Mode 2 — PostgreSQL Is Working

```json
{
  "status": "ready",
  "checks": {
    "database": "ok"
  }
}
```

HTTP status: `200 OK`

The API successfully connected to PostgreSQL and executed `SELECT 1`.

### Mode 3 — PostgreSQL Is Unavailable

```json
{
  "status": "not_ready",
  "checks": {
    "database": "error"
  }
}
```

HTTP status: `503 Service Unavailable`

The application cannot satisfy its database dependency.

## 5.5 Readiness Decision Diagram

```text
              /readyz Request
                     |
                     v
                get_engine()
                     |
              +------+------+
              |             |
              v             v
          Engine None    Engine Exists
              |             |
              v             v
       database=skipped  engine.connect()
                            |
                            v
                       SELECT 1
                            |
                      +-----+-----+
                      |           |
                      v           v
                   Success      Failure
                      |           |
                      v           v
                database=ok  database=error
                      |           |
                      v           v
                  HTTP 200    HTTP 503
```

---

# 6. Verify Python Before Docker

Run these commands from `backend/`:

```powershell
ruff check .
ruff format .
mypy app
pytest -v
```

Responsibilities:

| Command | Purpose |
|---|---|
| `ruff check .` | Checks code quality |
| `ruff format .` | Formats Python files |
| `mypy app` | Checks application types |
| `pytest -v` | Runs tests |

At this stage, the original six unit tests should still pass when `CF_DATABASE_URL` is not configured.

---

# 7. Package the API Using Docker

**File:** `backend/Dockerfile`

## 7.1 Why Do We Need Docker?

The API currently runs in your local Python environment.

That environment may differ from another developer's machine or a production server.

Docker packages the application and its runtime dependencies into an image.

The image can then be started as a container.

| Term | Meaning |
|---|---|
| Image | Packaged template containing the application and dependencies |
| Container | Running instance of an image |

For CloudForge, containerization is important because the platform will eventually deploy applications as containers in Kubernetes.

## 7.2 Create backend/Dockerfile

```dockerfile
# syntax=docker/dockerfile:1.7

# ==========================================
# STAGE 1: BUILDER
# ==========================================

FROM python:3.12-slim AS builder

WORKDIR /src

COPY pyproject.toml ./
COPY app ./app

RUN pip install --no-cache-dir --prefix=/install .

# ==========================================
# STAGE 2: RUNTIME
# ==========================================

FROM python:3.12-slim AS runtime

# Create an unprivileged application user.
RUN groupadd --system app && \
    useradd --system --gid app --create-home app

WORKDIR /app

# Copy installed Python dependencies.
COPY --from=builder /install /usr/local

# Copy application source.
COPY --chown=app:app app ./app

# Run as a non-root user.
USER app

EXPOSE 8000

# Container health check.
HEALTHCHECK --interval=30s \
    --timeout=3s \
    --start-period=10s \
    --retries=3 \
    CMD python -c "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/health', timeout=2).status == 200 else 1)"

# Start FastAPI.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

## 7.3 Understand the Multi-Stage Build

We have two Docker build stages.

```text
                 DOCKER BUILD
                      |
                      v
          +-------------------------+
          |     STAGE 1: BUILDER    |
          |                         |
          | Python 3.12 slim        |
          |                         |
          | Copy pyproject.toml     |
          | Copy application       |
          |                         |
          | pip install .           |
          |                         |
          | Installed dependencies |
          +------------+------------+
                       |
                       | Copy installed files
                       v
          +-------------------------+
          |     STAGE 2: RUNTIME    |
          |                         |
          | Clean Python image      |
          |                         |
          | Copy dependencies       |
          | Copy application        |
          |                         |
          | Create app user         |
          | Run Uvicorn             |
          +-------------------------+
```

### Why two stages?

The builder stage installs the project.

The runtime stage receives the installed application and dependencies.

The final image does not need the full build environment.

This keeps the runtime image cleaner and can reduce its size.

## 7.4 Important Dockerfile Instructions

| Instruction | Meaning |
|---|---|
| `FROM` | Selects a base image |
| `WORKDIR` | Sets the working directory |
| `COPY` | Copies files into the image |
| `RUN` | Executes commands during image building |
| `USER` | Sets the user running the application |
| `EXPOSE` | Documents the application port |
| `HEALTHCHECK` | Defines a container health check |
| `CMD` | Defines the default startup command |

## 7.5 Why Run as a Non-Root User?

```dockerfile
RUN groupadd --system app && \
    useradd --system --gid app --create-home app

USER app
```

Linux users have different permissions.

Root has broad system permissions.

The `app` user has fewer privileges.

Running the API as a non-root user follows the principle of least privilege.

This is an important container-security practice.

## 7.6 Why Does Uvicorn Use 0.0.0.0?

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Inside a container:

- `127.0.0.1` means loopback inside that container.
- `0.0.0.0` means listen on all available container network interfaces.

We use `0.0.0.0` so Docker can forward incoming traffic to Uvicorn.

## 7.7 Understand app.main:app

```text
app.main:app
 |   |   |
 |   |   +------ Variable named app
 |   |
 |   +---------- main.py module
 |
 +-------------- app Python package
```

Uvicorn imports the `app` variable from `app/main.py`.

## 7.8 Docker HEALTHCHECK Versus /readyz

This distinction is important.

The Dockerfile uses:

```text
/health
```

The application also exposes:

```text
/readyz
```

They have different responsibilities.

| Check | Responsibility |
|---|---|
| Docker HEALTHCHECK | Determines whether the container's application process responds |
| FastAPI `/health` | Basic application health endpoint |
| FastAPI `/readyz` | Determines whether the application can satisfy its dependencies |

Docker's health check does not automatically control Kubernetes traffic routing.

Kubernetes has its own liveness and readiness probes, which we will study later.

---

# 8. Add .dockerignore

**File:** `backend/.dockerignore`

## 8.1 Create the File

```dockerignore
__pycache__/
*.pyc
.pytest_cache/
.mypy_cache/
.ruff_cache/
.venv/
tests/
conftest.py
check.ps1
*.md
.git/
.env
.env.*
```

## 8.2 Why Do We Need It?

Docker sends a build context to the Docker builder.

The build context is the set of files available to Docker during the build.

We do not need local virtual environments, caches, Git history, tests, or local environment files in the production image.

`.dockerignore` tells Docker which files to leave out of the build context.

Examples:

- `.venv/`: Local Python environment.
- `__pycache__/`: Generated Python bytecode.
- `.git/`: Repository history.
- `tests/`: Not required to run the production API.
- `.env`: Local environment configuration.

---

# 9. Run PostgreSQL and FastAPI Together

**File:** `docker-compose.yml`

## 9.1 Why Do We Need Docker Compose?

We now have two services:

1. PostgreSQL.
2. CloudForge API.

We could start each container manually.

However, we would need to manage:

- Container networks.
- Port mappings.
- Environment variables.
- Persistent volumes.
- Startup ordering.
- Health checks.

Docker Compose describes multiple services in one YAML file.

## 9.2 Create docker-compose.yml

Create this file in the repository root.

Important: It belongs in `CloudForge/`, not `CloudForge/backend/`.

```yaml
services:
  postgres:
    image: postgres:16-alpine

    environment:
      POSTGRES_USER: cloudforge
      POSTGRES_PASSWORD: cloudforge
      POSTGRES_DB: cloudforge

    ports:
      - "5432:5432"

    volumes:
      - pgdata:/var/lib/postgresql/data

    healthcheck:
      test:
        - CMD-SHELL
        - pg_isready -U cloudforge -d cloudforge
      interval: 5s
      timeout: 3s
      retries: 5

  api:
    build:
      context: ./backend

    ports:
      - "8000:8000"

    environment:
      CF_DATABASE_URL: postgresql+psycopg://cloudforge:cloudforge@postgres:5432/cloudforge

    depends_on:
      postgres:
        condition: service_healthy

volumes:
  pgdata:
```

**Security note:** These credentials are only for local development. Never reuse them for a publicly accessible or production database.

## 9.3 Understand the PostgreSQL Service

```yaml
postgres:
  image: postgres:16-alpine
```

This tells Compose to run PostgreSQL 16 using the Alpine image.

### Initialize the database

```yaml
environment:
  POSTGRES_USER: cloudforge
  POSTGRES_PASSWORD: cloudforge
  POSTGRES_DB: cloudforge
```

These variables initialize:

- Database user.
- Database password.
- Database name.

### Publish the PostgreSQL port

```yaml
ports:
  - "5432:5432"
```

The format is:

```text
HOST_PORT:CONTAINER_PORT
```

PostgreSQL's container port 5432 is reachable on host port 5432.

### Persist database data

```yaml
volumes:
  - pgdata:/var/lib/postgresql/data
```

A named Docker volume stores PostgreSQL data outside the container's temporary writable layer.

This means database data survives when containers are stopped and removed.

### PostgreSQL health check

```yaml
healthcheck:
  test:
    - CMD-SHELL
    - pg_isready -U cloudforge -d cloudforge
  interval: 5s
  timeout: 3s
  retries: 5
```

`pg_isready` checks whether PostgreSQL is accepting connections.

Compose repeats this check until PostgreSQL becomes healthy or retries are exhausted.

## 9.4 Understand the API Service

```yaml
api:
  build:
    context: ./backend
```

Compose builds the API image using the Dockerfile inside `backend/`.

### Publish the API port

```yaml
ports:
  - "8000:8000"
```

The API's container port 8000 is published on host port 8000.

### Pass the database URL

```yaml
environment:
  CF_DATABASE_URL: postgresql+psycopg://cloudforge:cloudforge@postgres:5432/cloudforge
```

Break the URL into parts:

```text
postgresql+psycopg://cloudforge:cloudforge@postgres:5432/cloudforge

|              |         |         |        |       |    |
|              |         |         |        |       |    +-- Database
|              |         |         |        |       +------- Port
|              |         |         |        +--------------- Hostname
|              |         |         +------------------------ Password
|              |         +---------------------------------- Username
|              +-------------------------------------------- Driver
+----------------------------------------------------------- Database type
```

### Why is the hostname postgres, not localhost?

Docker Compose creates an internal network.

Services can communicate using their service names.

Inside the API container:

- `postgres` means the PostgreSQL container.
- `localhost` means the API container itself.

Therefore, the API uses `postgres` as its database hostname.

### Wait for PostgreSQL

```yaml
depends_on:
  postgres:
    condition: service_healthy
```

This tells Compose to wait for PostgreSQL's health check before starting the API.

It prevents the common startup race where the API starts before PostgreSQL is ready.

However, PostgreSQL can fail after startup. That is why `/readyz` remains important.

## 9.5 Docker Compose Architecture

```text
                  YOUR COMPUTER
                       |
            +----------+----------+
            |                     |
            |                     |
      localhost:8000        localhost:5432
            |                     |
            v                     v
     +-------------+       +-------------+
     | API         |       | PostgreSQL  |
     | Container   |       | Container   |
     |             |       |             |
     | FastAPI     |------>| Database    |
     | Uvicorn     |       | Port 5432   |
     +-------------+       +-------------+
            |                     |
            +----------+----------+
                       |
                 Docker Network
                       |
                 Service DNS:
                    postgres

              Named Docker Volume
                     pgdata
                       |
                       v
                PostgreSQL Data
```

Important networking distinction:

| Where code runs | Database hostname |
|---|---|
| API inside Docker Compose | `postgres` |
| Pytest running on Windows host | `localhost` |

---

# 10. Build and Run the Stack

Run this from the repository root:

```powershell
cd C:\projects\CloudForge

docker compose up --build
```

What happens?

1. Compose reads `docker-compose.yml`.
2. It pulls PostgreSQL if necessary.
3. It starts PostgreSQL.
4. It waits for the PostgreSQL health check.
5. It builds the API image.
6. It starts the API with `CF_DATABASE_URL`.
7. FastAPI becomes accessible through port 8000.

## 10.1 Test the Endpoints

Open another PowerShell window.

```powershell
curl.exe http://127.0.0.1:8000/health
```

Then:

```powershell
curl.exe http://127.0.0.1:8000/readyz
```

Expected readiness response:

```json
{
  "status": "ready",
  "checks": {
    "database": "ok"
  }
}
```

The important result is:

```json
"database": "ok"
```

The API has now connected to PostgreSQL and executed `SELECT 1`.

## 10.2 Verify the Container User

```powershell
docker compose exec api whoami
```

Expected output:

```text
app
```

This proves that the API container is running as the non-root user.

## 10.3 Verify Docker Health Status

```powershell
docker compose ps
```

Check the STATUS column.

After the health check runs successfully, the API should show `healthy`.

PostgreSQL should also show `healthy`.

## 10.4 Inspect Logs

```powershell
docker compose logs api
```

PostgreSQL:

```powershell
docker compose logs postgres
```

Follow logs continuously:

```powershell
docker compose logs -f
```

## 10.5 Stop the Stack

```powershell
docker compose down
```

This stops and removes:

- API container.
- PostgreSQL container.
- Compose network.

It keeps the named `pgdata` volume.

To delete the database volume too:

```powershell
docker compose down -v
```

**Warning:** `-v` deletes the local PostgreSQL data stored in that Compose volume.

---

# 11. Expand the Test Suite

In Note 1, we wrote six tests.

Now we add six more unit/API tests and one integration test.

The distinction is important.

| Test type | Requires PostgreSQL? |
|---|---|
| Unit/API tests | No |
| Integration test | Yes |

## 11.1 Update backend/tests/test_health.py

Keep the original six tests.

Add these six tests to the same file.

```python
def test_health_counter_increments():
    import re

    def get_counter_value() -> float:
        response = client.get("/metrics")
        assert response.status_code == 200

        for line in response.text.splitlines():
            if line.startswith("cloudforge_health_checks_total "):
                return float(line.split()[-1])

        raise AssertionError("Health metric not found")

    before = get_counter_value()

    client.get("/health")

    after = get_counter_value()

    assert after > before


def test_openapi_docs_available():
    response = client.get("/docs")

    assert response.status_code == 200
    assert "text/html" in response.headers["content-type"]


def test_openapi_json_available():
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "CloudForge API"


def test_unknown_route_returns_404():
    response = client.get("/this-does-not-exist")

    assert response.status_code == 404


def test_readyz_returns_503_when_database_check_fails(monkeypatch):
    from app import main as main_module

    class BrokenEngine:
        def connect(self):
            raise RuntimeError("simulated database failure")

    monkeypatch.setattr(
        main_module,
        "get_engine",
        lambda: BrokenEngine(),
    )

    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["database"] == "error"


def test_readyz_skipped_when_no_database_configured(monkeypatch):
    from app import main as main_module

    monkeypatch.setattr(
        main_module,
        "get_engine",
        lambda: None,
    )

    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json()["checks"]["database"] == "skipped"
```

Note: Remove the unused `import re` from the first test if you keep this exact version without using regular expressions. The test itself can be simplified to:

```python
def test_health_counter_increments():
    def get_counter_value() -> float:
        response = client.get("/metrics")
        assert response.status_code == 200

        for line in response.text.splitlines():
            if line.startswith("cloudforge_health_checks_total "):
                return float(line.split()[-1])

        raise AssertionError("Health metric not found")

    before = get_counter_value()

    client.get("/health")

    after = get_counter_value()

    assert after > before
```

Use the simplified version in the final file.

## 11.2 What Are We Testing?

| Test | What it proves |
|---|---|
| Health counter | Metric value increases after a health request |
| `/docs` | Swagger UI is available |
| `/openapi.json` | FastAPI exposes its OpenAPI schema |
| Unknown route | Undefined routes return HTTP 404 |
| Database failure | Failed database checks return HTTP 503 |
| Missing database | Readiness supports skipped database mode |

## 11.3 What Is monkeypatch?

`monkeypatch` is a pytest fixture that temporarily changes a function or value during a test.

Example:

```python
monkeypatch.setattr(
    main_module,
    "get_engine",
    lambda: None,
)
```

This replaces `main_module.get_engine` with a small function that returns `None`.

Pytest restores the original function after the test finishes.

Why is this useful?

We can test both success and failure paths without needing to stop PostgreSQL or break a real connection.

---

# 12. Add a Real Database Integration Test

**File:** `backend/tests/test_integration.py`

Create this file:

```python
import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.integration
def test_readyz_with_real_database():
    client = TestClient(app)

    response = client.get("/readyz")

    assert response.status_code == 200

    body = response.json()

    assert body["status"] == "ready"
    assert body["checks"]["database"] == "ok"
```

## 12.1 Understand the Test

### Mark it as an integration test

```python
@pytest.mark.integration
```

This identifies the test as one requiring an external service.

We can select it using:

```powershell
pytest -m integration
```

### Create the test client

```python
client = TestClient(app)
```

This calls FastAPI in-process.

### Call readiness

```python
response = client.get("/readyz")
```

This executes the real database readiness logic.

### Assert success

```python
assert body["checks"]["database"] == "ok"
```

The key difference from our unit tests is that this test expects PostgreSQL to be available.

### Important: Configure Before Import

Our settings object is created when `app.config` is imported.

Therefore, `CF_DATABASE_URL` must be set before starting pytest.

The integration test should not merely check whether an environment variable exists. It should verify the real database interaction through `/readyz`.

---

# 13. Run the Tests in Three Ways

## 13.1 Unit Tests Only — No Database Required

Run from `backend/`:

```powershell
pytest -v -m "not integration"
```

Expected:

```text
12 passed, 1 deselected
```

Why?

- Six original tests.
- Six additional tests.
- One integration test is deselected.

These tests should not require Docker or PostgreSQL.

## 13.2 Integration Test — Real PostgreSQL Required

First, start the services from the repository root:

```powershell
cd C:\projects\CloudForge

docker compose up -d
```

Wait until PostgreSQL is healthy:

```powershell
docker compose ps
```

Open PowerShell and navigate to `backend/`:

```powershell
cd C:\projects\CloudForge\backend
```

Set the host-side database URL:

```powershell
$env:CF_DATABASE_URL = "postgresql+psycopg://cloudforge:cloudforge@localhost:5432/cloudforge"
```

Run the integration test:

```powershell
pytest -v -m integration
```

Expected:

```text
1 passed
```

Remove the environment variable:

```powershell
Remove-Item Env:CF_DATABASE_URL
```

Stop Compose from the repository root:

```powershell
cd C:\projects\CloudForge

docker compose down
```

### Why localhost here?

The integration test runs on your Windows host, not inside the API container.

Docker Compose publishes PostgreSQL's port 5432 to the host.

Therefore:

```text
Host-side pytest
       |
       v
localhost:5432
       |
       v
PostgreSQL container
```

## 13.3 Run All Tests With PostgreSQL Available

Start Docker Compose:

```powershell
cd C:\projects\CloudForge

docker compose up -d
```

Navigate to backend:

```powershell
cd backend
```

Set the database URL:

```powershell
$env:CF_DATABASE_URL = "postgresql+psycopg://cloudforge:cloudforge@localhost:5432/cloudforge"
```

Run everything:

```powershell
pytest -v
```

Expected:

```text
13 passed
```

Clean up:

```powershell
Remove-Item Env:CF_DATABASE_URL

cd ..

docker compose down
```

---

# 14. Update the Local Check Script

**File:** `backend/check.ps1`

Replace the existing script with:

```powershell
$ErrorActionPreference = "Stop"

Write-Host "==> Ruff check" -ForegroundColor Cyan
ruff check --fix .

Write-Host "==> Ruff format" -ForegroundColor Cyan
ruff format .

Write-Host "==> Mypy" -ForegroundColor Cyan
mypy app

Write-Host "==> Unit tests" -ForegroundColor Cyan
pytest -v -m "not integration"

Write-Host "`nAll checks passed." -ForegroundColor Green
```

Run it from `backend/`:

```powershell
.\check.ps1
```

## 14.1 Why Does Local Ruff Format, but CI Only Checks?

Locally, we want to fix formatting:

```powershell
ruff format .
```

In CI, we want to verify formatting without modifying files:

```powershell
ruff format --check .
```

Responsibilities:

```text
       DEVELOPER MACHINE
       -----------------

       ruff check --fix .
       ruff format .
       mypy app
       pytest -v -m "not integration"

                |
                v

          Fix local issues


       GITHUB ACTIONS
       ---------------

       ruff check .
       ruff format --check .
       mypy app
       pytest -v -m "not integration"

                |
                v

        Verify committed code
```

CI should run unit tests without requiring PostgreSQL.

The integration test is executed locally with Docker Compose at this checkpoint.

---

# 15. Understand the Final Project Structure

After completing this lesson, your project should look approximately like this:

```text
CloudForge/
|
+-- .github/
|   |
|   +-- workflows/
|       |
|       +-- ci.yml
|
+-- backend/
|   |
|   +-- app/
|   |   |
|   |   +-- __init__.py
|   |   +-- main.py
|   |   +-- config.py
|   |   +-- db.py
|   |
|   +-- tests/
|   |   |
|   |   +-- test_health.py
|   |   +-- test_integration.py
|   |
|   +-- Dockerfile
|   +-- .dockerignore
|   +-- pyproject.toml
|   +-- check.ps1
|
+-- docs/
|   |
|   +-- notes/
|       |
|       +-- note1.md
|       +-- note2.md
|
+-- docker-compose.yml
|
+-- README.md
|
+-- .gitignore
```

Some files, such as `ci.yml`, `README.md`, and `.gitignore`, were created in Note 1.

Do not recreate them unnecessarily.

---

# 16. Commit and Push the Work

From the repository root:

```powershell
cd C:\projects\CloudForge
```

Stage the changes:

```powershell
git add -A
```

Inspect what will be committed:

```powershell
git status
```

Check that local-only files are not staged:

- `.venv/`
- `__pycache__/`
- `.pytest_cache/`
- Local `.env` files.
- Database files.
- Local secrets.

Commit:

```powershell
git commit -m "feat(backend): Postgres integration and containerized stack"
```

Push:

```powershell
git push
```

GitHub Actions should execute the CI workflow.

Open the repository's Actions tab and verify that the workflow is green.

---

# 17. Common Problems and Solutions

| Problem | What to check |
|---|---|
| `ModuleNotFoundError: No module named 'sqlalchemy'` | Reinstall dependencies from `backend/` |
| `ModuleNotFoundError: No module named 'psycopg'` | Check that `psycopg[binary]` installed correctly |
| `/readyz` says `skipped` in Docker | Check `CF_DATABASE_URL` on the API service |
| `/readyz` says `error` in Docker | Check PostgreSQL health, URL, credentials, and hostname |
| Connection refused on `localhost:5432` | Check that Compose is running and port 5432 is published |
| API cannot resolve hostname `postgres` | Check that both services share the Compose network |
| Docker Compose cannot find a file | Run the command from the repository root |
| API container exits immediately | Inspect `docker compose logs api` |
| PostgreSQL container exits | Inspect `docker compose logs postgres` |
| Container runs as root | Check that the Dockerfile contains `USER app` |
| Integration test is skipped or fails | Check environment variable and PostgreSQL availability |
| Ruff reports formatting errors | Run `ruff format .` |

Useful commands:

```powershell
docker compose ps

docker compose logs api

docker compose logs postgres

docker compose logs -f

docker compose exec api whoami
```

---

# 18. What Did We Actually Achieve?

## Before This Checkpoint

```text
          FastAPI
             |
      +------+------+
      |      |      |
      v      v      v
   /health /readyz /metrics
             |
             v
      Database skipped

      Tests: 6
      Database: Not connected
      Docker: Not configured
```

## After This Checkpoint

```text
                  FastAPI
                     |
          +----------+----------+
          |          |          |
          v          v          v
       /health    /readyz    /metrics
                     |
                     v
              SQLAlchemy Engine
                     |
                     v
                   Psycopg
                     |
                     v
                PostgreSQL


               Docker Compose
                     |
             +-------+-------+
             |               |
             v               v
         API Container  PostgreSQL Container
             |               |
             +-------+-------+
                     |
               Docker Network

              Named Volume
                  pgdata


                 Testing
                    |
             +------+------+
             |             |
             v             v
          12 Unit      1 Integration
           Tests           Test

                    |
                    v
               CI Pipeline
                    |
             +------+------+
             |      |       |
             v      v       v
           Ruff   Mypy   Pytest
```

## Concepts You Have Practised

1. Environment-based application configuration.
2. Database drivers and connection management.
3. Lazy resource creation.
4. SQLAlchemy connection pooling.
5. Database readiness checks.
6. Multi-stage Docker builds.
7. Non-root containers.
8. Container health checks.
9. Docker networking.
10. Docker service discovery.
11. Persistent Docker volumes.
12. Docker Compose.
13. Unit testing versus integration testing.
14. Pytest monkeypatching.
15. Automated quality checks in CI.

These are common building blocks in production backend services and containerized platforms.

---

# 19. Quick Revision Questions

Try answering these without looking at the answers.

1. Why did we add SQLAlchemy?
2. What is Psycopg's responsibility?
3. Why should the database URL come from an environment variable?
4. What does `env_prefix="CF_"` do?
5. What does `str | None = None` mean?
6. What is a SQLAlchemy Engine?
7. What does lazy engine creation mean?
8. Why should importing the application not require PostgreSQL?
9. What does `pool_pre_ping=True` protect us from?
10. What does `SELECT 1` prove?
11. Why does `/readyz` return HTTP 503 when the database check fails?
12. What is the difference between a Docker image and a container?
13. Why do we use a multi-stage Docker build?
14. Why does the container run as `app` instead of root?
15. Why does Uvicorn listen on `0.0.0.0` inside the container?
16. What does `.dockerignore` do?
17. Why does the API use hostname `postgres` inside Compose?
18. Why does a host-side integration test use `localhost`?
19. What is a named volume?
20. Why do we need `pgdata`?
21. What is the difference between a unit test and an integration test?
22. What does monkeypatch do?
23. Why must `CF_DATABASE_URL` be configured before pytest imports the application?
24. Why does CI run unit tests without PostgreSQL?
25. Why does local Ruff format code while CI only checks formatting?

## Answers

1. To manage database engines, connections, and SQL execution from Python.
2. To provide the PostgreSQL driver that communicates with the database server.
3. So each environment can supply its own configuration without hardcoding credentials or addresses.
4. It maps settings such as `database_url` to environment variables such as `CF_DATABASE_URL`.
5. The value can be a string or None; its default is None.
6. The SQLAlchemy object that manages database connectivity and connection pooling.
7. Create the engine only when the application needs it.
8. Unit tests should be able to import and test the application without requiring an external database.
9. It detects stale pooled connections before they are reused.
10. It proves that the database accepted the connection and successfully executed a simple query.
11. Because the application cannot satisfy its database dependency and should not receive normal traffic.
12. An image is a packaged template; a container is a running instance of that image.
13. To keep build-time tooling out of the final runtime image.
14. To reduce privileges and follow least-privilege security practices.
15. So traffic can reach the service through its container network interface and Docker port mapping.
16. It excludes unnecessary files from Docker's build context.
17. Compose resolves service names through its internal DNS.
18. The test runs on the host, where Compose publishes PostgreSQL's port.
19. A Docker-managed storage location that exists independently of a container.
20. To preserve PostgreSQL data when containers are stopped or removed.
21. A unit test does not require the real external service; an integration test verifies communication with it.
22. It temporarily replaces a function or value during a test and restores it afterward.
23. Because the settings object is created when the application configuration module is imported.
24. To keep CI fast and independent of external infrastructure.
25. Developers can fix formatting locally; CI should verify committed code without changing it.

---

# 20. The One-Minute Explanation

In this checkpoint, we connected CloudForge's FastAPI backend to PostgreSQL.

We added SQLAlchemy to manage database connectivity and Psycopg as the PostgreSQL driver.

Pydantic Settings reads the database URL from `CF_DATABASE_URL`, and our database engine is created lazily so unit tests can run without PostgreSQL.

We updated `/readyz` to execute `SELECT 1`.

If no database URL exists, the database check is skipped. If PostgreSQL is available, it returns `ok`. If the connection or query fails, readiness returns HTTP 503.

Next, we created a multi-stage Dockerfile that installs the application and runs it as a non-root user.

Docker Compose starts the API and PostgreSQL together, waits for PostgreSQL to become healthy, and preserves database data in a named volume.

Finally, we added tests for the new behaviours and separated unit tests from the real-database integration test.

## Remember the Entire Connection

```text
              CF_DATABASE_URL
                      |
                      v
               Pydantic Settings
                      |
                      v
              SQLAlchemy Engine
                      |
                      v
                   Psycopg
                      |
                      v
                 PostgreSQL
                      |
                      v
               SELECT 1 Query
                      |
                      v
              /readyz Response
                      |
                +-----+-----+
                |           |
                v           v
                ok         error
                |           |
                v           v
             HTTP 200    HTTP 503


             Docker Compose
                    |
             +------+------+
             |             |
             v             v
         API Container  PostgreSQL
             |             |
             +------+------+
                    |
               Docker Network

                    |
                    v
             Pytest + CI
                    |
                    v
             Verified Backend
```

**The complete flow:**

`CF_DATABASE_URL → Pydantic Settings → SQLAlchemy → Psycopg → PostgreSQL → /readyz → Docker Compose → Pytest → GitHub Actions`

---

# 21. Save and Verify the Note

Save this file as:

```text
C:\projects\CloudForge\docs\notes\note2.md
```

Use UTF-8 encoding without BOM.

In VS Code:

1. Open `note2.md`.
2. Click the encoding indicator in the bottom-right corner.
3. Select Save with Encoding.
4. Choose UTF-8.

## Final Sanity Checks

From `backend/`:

```powershell
cd C:\projects\CloudForge\backend

# Run all local code checks.
.\check.ps1

# Verify formatting.
ruff format --check .

# Verify unit tests.
pytest -v -m "not integration"
```

Expected:

```text
12 passed, 1 deselected
```

Then commit the documentation:

```powershell
cd C:\projects\CloudForge

git add docs/notes/note2.md

git commit -m "docs(notes): add Note 2 - Postgres, Docker, and integration testing"

git push
```

**End of Note 2 — CloudForge PostgreSQL and Containerization.**
