
# Note 2 — CloudForge: PostgreSQL, Docker, and Integration Testing

> **Goal:** Build on Note 1 and learn how the CloudForge API connects to PostgreSQL, runs in Docker, and is tested.
>
> **How to use this note:** Follow the sections in order. Run commands from the directory shown, and keep the code examples for each file together. The final sections explain how to test the result and review the main ideas.

## Before You Begin

- Complete Note 1 so the FastAPI app and its original tests already exist.
- Have Python 3.12, Git, and Docker Desktop installed.
- Use PowerShell for the commands in this note.
- A command that says `cd C:\projects\CloudForge` runs from the repository root. A command that says `cd C:\projects\CloudForge\backend` runs from the backend folder.

You will use two database addresses in this lesson:

| Where the Python code runs | Database host in the URL |
|---|---|
| API inside Docker Compose | `postgres` |
| Tests running directly in PowerShell | `localhost` |

This difference is important: `localhost` always means “this machine or container,” not “the other service.”

---

# 1. Start with the Big Picture

In Note 1, we created a basic FastAPI application with three endpoints:

| Endpoint | Responsibility |
|---|---|
| `/health` | Checks whether the API process responds. |
| `/readyz` | Checks whether the API is ready to receive traffic. |
| `/metrics` | Exposes application metrics for Prometheus. |

At that point, `/readyz` did not contact a database. Its database result was only a placeholder:

```python
checks = {
    "database": "skipped",
}
```

This note replaces that placeholder with a real PostgreSQL check, then shows how Docker runs the API and database together.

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

Here is the job of each component:

- FastAPI handles HTTP requests.
- SQLAlchemy manages database access.
- Psycopg communicates with PostgreSQL.
- Docker packages and runs services.
- Docker Compose connects multiple containers.
- Pytest verifies application behaviour.
- GitHub Actions runs code checks automatically when changes are pushed.

---

# 2. Add Database Dependencies

## 2.1 What Are SQLAlchemy and Psycopg?

The API needs two Python packages to talk to PostgreSQL:

| Package | Responsibility |
|---|---|
| `sqlalchemy` | Python database toolkit. Creates engines, manages connections, and executes SQL. |
| `psycopg[binary]` | PostgreSQL driver. Communicates with a PostgreSQL server. |

They do different jobs. Think of SQLAlchemy as the connection manager and Psycopg as the PostgreSQL-speaking driver:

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

Your application asks SQLAlchemy to run a query. SQLAlchemy uses Psycopg to send that query to PostgreSQL.

## 2.2 Update backend/pyproject.toml

Update `backend/pyproject.toml` so its dependencies and settings match this example. If the file contains project-specific entries not shown here, keep them and add only the relevant settings instead of deleting them.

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

These add SQLAlchemy and Psycopg to the project. Installing the project again in the next step makes them available in your virtual environment.

**B. Build system**

```toml
[build-system]
requires = ["setuptools>=68", "wheel"]
build-backend = "setuptools.build_meta"
```

This tells packaging tools how to build and install the project.

- `setuptools` is the build backend.
- `wheel` provides wheel-package support.
- `build-backend` identifies the tool performing the build.

**C. Package discovery**

```toml
[tool.setuptools.packages.find]
include = ["app*"]
```

This tells setuptools to include the `app` package and its subpackages when installing the project.

**D. Integration test marker**

```toml
markers = [
    "integration: requires external services",
]
```

This gives PostgreSQL-dependent tests a label, so they can be run separately from tests that do not need a database.

## 2.3 Reinstall the Project

Open PowerShell and go to the backend directory:

```powershell
cd C:\projects\CloudForge\backend
```

Activate the virtual environment if you created one:

```powershell
.venv\Scripts\Activate.ps1
```

Install or update the project and its development tools:

```powershell
pip install -e ".[dev]"
```

Understand the command:

| Part | Meaning |
|---|---|
| `.` | Current project directory |
| `-e` | Editable installation |
| `[dev]` | Install optional development dependencies |

Check that both database packages are installed:

```powershell
pip show sqlalchemy
pip show psycopg
```

---

# 3. Add Application Configuration

**File:** `backend/app/config.py`

## 3.1 Why Do We Need Configuration?

The API needs a database URL to connect to PostgreSQL.

Putting that URL directly in Python code would couple the code to one database and could expose a password.

Problems:

- Different environments use different database addresses.
- Database passwords should not be committed to Git.
- Local development and production require different configurations.
- Tests should be able to run without PostgreSQL.

Instead, the running environment supplies configuration. An environment variable is a named value available to a process.

An environment variable is a value supplied to a running process by its environment.

Example:

```text
CF_DATABASE_URL=postgresql+psycopg://cloudforge:password@localhost:5432/cloudforge
```

Here, `localhost` is an example for code running on your computer. The API container uses `postgres` as the host; the host-side integration test uses `localhost`.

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

`BaseSettings` lets a class load and validate application settings, including values from environment variables.

`SettingsConfigDict` configures how the class reads configuration.

### Create the settings class

```python
class Settings(BaseSettings):
```

This class declares the configuration values CloudForge understands.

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

For example, `database_url` maps to `CF_DATABASE_URL`. The prefix helps distinguish CloudForge settings from other environment variables.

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

Read the annotation and default separately:

- `str | None`: the value may be a string or `None`.
- `= None`: use `None` when no value is supplied.

We now have two operating modes.

| Situation | database_url | Behaviour |
|---|---|---|
| Unit tests without database | `None` | Skip database check |
| Docker Compose with PostgreSQL | Database URL | Perform real database check |

### Create the settings object

```python
settings = Settings()
```

This creates a settings object when the module is first imported.

Other modules can import this object and read its values. Because it is created during import, set environment variables before starting Python or pytest.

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

## 3.5 How Docker Compose Supplies Settings

Docker Compose does not give the YAML file to Python. Instead, it places the configured value in the API container's process environment before starting the API:

```yaml
environment:
  CF_DATABASE_URL: postgresql+psycopg://cloudforge:cloudforge@postgres:5432/cloudforge
```

The value travels through these steps:

```text
docker-compose.yml → Docker sets OS environment → os.environ → Settings() → settings.database_url
```

`os.environ` is Python's view of the environment for the current process. The API reads the environment supplied to its container; it does not automatically read values from your PowerShell process or the PostgreSQL container.

`Settings()` matches each field to an environment variable using `env_prefix` and the field name:

| Python field | Environment variable |
|---|---|
| `service_name` | `CF_SERVICE_NAME` |
| `service_version` | `CF_SERVICE_VERSION` |
| `database_url` | `CF_DATABASE_URL` |

For this `Settings` class, Pydantic Settings uses the first available value in this order:

1. Explicit constructor arguments, such as `Settings(database_url="...")`.
2. Environment variables.
3. The field default, such as `database_url = None`.

This example does not configure a dotenv file or a secrets directory.

For Docker Compose:

- A matching variable overrides the field default.
- An unset variable falls back to the field default.
- `extra="ignore"` tells the settings model to ignore unrelated configuration entries.
- Pydantic validates and converts the selected value.
- An invalid value raises `ValidationError` during `Settings()` creation.

Do not set `CF_DATABASE_URL` to an empty string to mean “no database.” An empty string is still a value, so the app will try to use it as a URL. Leave the variable unset to use the `None` default.

To see the difference between the environment value and the final settings object, run these commands while the stack is running:

```powershell
docker compose exec api python -c "import os; print(os.environ.get('CF_DATABASE_URL'))"
docker compose exec api python -c "from app.config import settings; print(settings.model_dump())"
```

---

# 4. Create the Database Engine

**File:** `backend/app/db.py`

## 4.1 What Is a Database Engine?

In SQLAlchemy, an Engine is the object your application uses to manage database access. It is not the database itself.

It knows how to:

- Create database connections.
- Manage connection pooling.
- Communicate through the configured database driver.
- Execute SQL using database connections.

Think of the Engine as a manager: it knows the URL and driver to use and manages reusable connections to PostgreSQL.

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

- `Engine` is the type of the object returned by SQLAlchemy.
- `create_engine` builds that object from a database URL.
- `settings` contains the URL loaded in Section 3.

### Start without an engine

```python
_engine: Engine | None = None
```

At application startup, no engine exists yet.

The variable can contain either:

- An SQLAlchemy Engine.
- `None`.

### Define the function

```python
def get_engine() -> Engine | None:
```

`get_engine()` returns:

- An Engine if database configuration exists.
- None if database configuration is absent.

### Use the global variable

```python
global _engine
```

This tells Python that the function will read and update `_engine`, which is stored outside the function.

### Create the engine only when necessary

```python
if _engine is None and settings.database_url is not None:
```

The `and` means both conditions must be true:

1. We have not created an engine.
2. A database URL exists.

Then:

```python
_engine = create_engine(
    settings.database_url,
    pool_pre_ping=True,
)
```

SQLAlchemy creates and saves the shared engine using the configured URL.

Finally:

```python
return _engine
```

Later calls reuse that same engine instead of creating another one.

## 4.4 What Is Lazy Creation?

Lazy creation means “wait until it is needed.” The app can start and its modules can be imported without immediately connecting to PostgreSQL.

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

`create_engine()` creates the SQLAlchemy Engine and prepares its connection pool. It does not normally open a database connection yet. The connection is opened when code asks for one:

The actual connection is opened when code requests one:

```python
engine.connect()
```

This separation matters: unit tests can import the app without a running database. A real connection is needed only when `/readyz` runs its query.

## 4.5 Why pool_pre_ping=True?

```python
pool_pre_ping=True
```

SQLAlchemy keeps a pool of connections so it can reuse them rather than opening a new one for every query.

Imagine:

1. The API connects to PostgreSQL.
2. PostgreSQL restarts.
3. The pool still contains a connection that was previously open.
4. The application attempts to reuse it.

`pool_pre_ping=True` asks SQLAlchemy to check a pooled connection before reusing it.

If the connection is no longer usable, SQLAlchemy can discard it and open another one.

This helps during database restarts.

---

# 5. Connect /readyz to PostgreSQL

**File:** `backend/app/main.py`

This section connects the endpoint from Note 1 to the database.

Previously, `/readyz` used a placeholder:

```python
checks = {
    "database": "skipped",
}
```

When a database URL is configured, `/readyz` will now send a small query to PostgreSQL.

## 5.1 Add Imports

Add these imports to the existing `main.py`:

```python
from sqlalchemy import text

from app.db import get_engine
```

Keep the other imports and endpoints from Note 1; add these imports alongside them.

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

In this lesson, no URL means “database check skipped.” This lets unit tests run without PostgreSQL.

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

`SELECT 1` is a small query that returns the number `1`. It does not change application data. If it succeeds, the API reached PostgreSQL and PostgreSQL ran a query.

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

If opening the connection or running the query raises an exception, the database check is marked as failed.

The response says only `"error"` rather than returning exception details that might expose internal information. A production service should also log useful diagnostic details securely.

### Step 6 — Calculate readiness

```python
ready = all(
    value in ("ok", "skipped")
    for value in checks.values()
)
```

`all()` returns `True` only if every check passes the condition:

- `ok` means the database query succeeded.
- `skipped` is accepted here because the database is optional for local unit tests.
- `error` makes the application not ready.

This optional-database behavior is for this learning checkpoint. A production deployment that requires PostgreSQL should not treat a skipped database check as ready.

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

The app is considered ready because this lesson allows it to run without a database. This is the mode used by unit tests.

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

The app cannot reach a dependency it needs, so it reports that it is not ready to receive traffic.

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

Before adding Docker, run the Python checks from `backend/`:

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

At this stage, the tests that do not require PostgreSQL should pass when `CF_DATABASE_URL` is unset. If a check fails, fix it before moving on; Docker adds another layer to troubleshoot.

---

# 7. Package the API Using Docker

**File:** `backend/Dockerfile`

## 7.1 Why Do We Need Docker?

So far, the API runs directly in your local Python environment.

That environment may differ from another developer's machine or a production server.

Docker packages the application and the software it needs into an **image**. Starting that image creates a **container**.

| Term | Meaning |
|---|---|
| Image | Packaged template containing the application and dependencies |
| Container | Running instance of an image |

For CloudForge, this is useful because the platform will eventually deploy applications as containers in Kubernetes.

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

This Dockerfile has two build stages: one to install the project, and another to create the smaller runtime image.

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

The builder stage installs the project and its dependencies. The runtime stage copies in the installed files and application code, but not the builder's extra files. This keeps the final image focused on running the API.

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

The root user has broad permissions. The `app` user has only the permissions it needs to run the API.

Running the API as a non-root user follows the principle of least privilege.

This is an important container-security practice.

## 7.6 Why Does Uvicorn Use 0.0.0.0?

```dockerfile
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Inside a container:

- `127.0.0.1` means loopback inside that container.
- `0.0.0.0` means listen on all available container network interfaces.

Uvicorn must listen on the container's network interfaces for Docker's port forwarding to reach it. This does not mean the database or API should automatically be exposed to the public internet; host port bindings and network rules also matter.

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

Uvicorn imports the variable named `app` from the module `app.main` (the file `app/main.py`).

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

Docker's health check reports the container's health to Docker. It does not automatically control Kubernetes traffic routing.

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

The build context is the set of files Docker can use while building the image.

We do not need local virtual environments, caches, Git history, tests, or local environment files in the production image.

`.dockerignore` tells Docker which files to leave out. This can make builds faster and keep local-only files out of the image.

For example:

- `.venv/`: Local Python environment.
- `__pycache__/`: Generated Python bytecode.
- `.git/`: Repository history.
- `tests/`: Not required to run the production API.
- `.env`: Local environment configuration.

---

# 9. Run PostgreSQL and FastAPI Together

**File:** `docker-compose.yml`

## 9.1 Why Do We Need Docker Compose?

The app now needs two services (programs that run together):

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

Docker Compose describes both services, their network, ports, startup order, and storage in one YAML file. You can then start or stop the stack with one command.

## 9.2 Create docker-compose.yml

Create this file in the repository root.

The repository root is `C:\projects\CloudForge`, not `C:\projects\CloudForge\backend`.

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

**Development-only credentials:** `cloudforge:cloudforge` is a simple, disposable example for local development. Do not reuse it in production or put real credentials in a committed Compose file. Removing a secret in a later commit does not erase it from Git history.

The current port mapping below does not explicitly restrict PostgreSQL to localhost. If this database should be reachable only from this computer, change the host mapping to `127.0.0.1:5432:5432` (explained in the next section). Secret scanning tools such as Gitleaks can help catch accidental commits, but they do not make committing real secrets safe. Later cloud deployments can use a secrets manager; Kubernetes can use Kubernetes Secrets and IRSA for AWS access instead of long-lived AWS keys. Those controls are not configured by this Compose example.

## 9.3 Understand the PostgreSQL Service

```yaml
postgres:
  image: postgres:16-alpine
```

This tells Compose to run PostgreSQL 16 using the Alpine image. Compose gives this service the name `postgres`, which the API will use as its database host.

### Initialize the database

```yaml
environment:
  POSTGRES_USER: cloudforge
  POSTGRES_PASSWORD: cloudforge
  POSTGRES_DB: cloudforge
```

These environment variables initialize:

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

This makes PostgreSQL's container port 5432 reachable through port 5432 on your computer.

With the current `5432:5432` mapping, Docker may publish the port on all host network interfaces; it is not explicitly limited to localhost. For a local-only development database, use:

```yaml
ports:
  - "127.0.0.1:5432:5432"
```

This restricts host access to this computer. Keep the credentials development-only either way.

### Persist database data

```yaml
volumes:
  - pgdata:/var/lib/postgresql/data
```

A named Docker volume stores PostgreSQL data separately from the container.

This means the data survives when you stop or remove the container. `docker compose down -v`, however, also removes the volume and its data.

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

Compose repeats this check until PostgreSQL reports healthy or the retries run out. This checks that the database is accepting connections; it does not prove that every API operation works.

## 9.4 Understand the API Service

```yaml
api:
  build:
    context: ./backend
```

Compose builds the API image using `backend/Dockerfile`.

### Publish the API port

```yaml
ports:
  - "8000:8000"
```

The API's container port 8000 is published on port 8000 of your computer. This lets you open the API at `http://127.0.0.1:8000`.

Like the database mapping, `8000:8000` is not explicitly limited to localhost. For local-only access, use `127.0.0.1:8000:8000`.

### Pass the database URL

```yaml
environment:
  CF_DATABASE_URL: postgresql+psycopg://cloudforge:cloudforge@postgres:5432/cloudforge
```

Read the URL from left to right:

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

Compose creates a private network for these services. Inside that network, each service can be reached by its Compose service name.

Inside the API container:

- `postgres` means the PostgreSQL container.
- `localhost` means the API container itself.

Therefore, the API uses `postgres` as the database hostname. From PowerShell, outside the Compose network, use the published host port and `localhost` instead.

### Wait for PostgreSQL

```yaml
depends_on:
  postgres:
    condition: service_healthy
```

This tells Compose not to start the API until PostgreSQL passes its health check.

It helps avoid a startup race: the API trying to connect before PostgreSQL is ready.

This only coordinates startup. PostgreSQL might fail later, so `/readyz` still needs to check the database when the API receives a readiness request.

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

Remember which network address to use:

| Where code runs | Database hostname |
|---|---|
| API inside Docker Compose | `postgres` |
| Pytest running on Windows host | `localhost` |

---

# 10. Build and Run the Stack

Run this from the repository root in PowerShell:

```powershell
cd C:\projects\CloudForge

docker compose up --build
```

Compose reads `docker-compose.yml`, builds the API image if needed, and pulls the PostgreSQL image if it is not available locally. It then starts PostgreSQL, waits for its health check to pass, and starts the API with `CF_DATABASE_URL`. The API is available at `http://127.0.0.1:8000`.

## 10.1 Test the Endpoints

Leave the first window running. Open a second PowerShell window to send requests to the API.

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

The important part of the response is:

```json
"database": "ok"
```

This confirms that `/readyz` connected to PostgreSQL and ran `SELECT 1`.

## 10.2 Verify the Container User

```powershell
docker compose exec api whoami
```

Expected output:

```text
app
```

This confirms the API process is running as the non-root user named `app`.

## 10.3 Verify Docker Health Status

```powershell
docker compose ps
```

Look at the `STATUS` column.

After Docker's health check succeeds, the API should show `healthy`.

PostgreSQL should also show `healthy`.

## 10.4 Inspect Logs

```powershell
docker compose logs api
```

PostgreSQL:

```powershell
docker compose logs postgres
```

To follow logs as they arrive, run:

```powershell
docker compose logs -f
```

Press `Ctrl+C` to stop following logs. This does not stop the containers.

## 10.5 Stop the Stack

```powershell
docker compose down
```

This stops and removes:

- API container.
- PostgreSQL container.
- Compose network.

It keeps the named `pgdata` volume, so your database data remains.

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

## 11.1 Add Tests to backend/tests/test_health.py

Keep the six tests from Note 1 and add these six tests to `test_health.py`:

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

    monkeypatch.setattr(main_module, "get_engine", lambda: BrokenEngine())
    response = client.get("/readyz")
    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["database"] == "error"


def test_readyz_skipped_when_no_database_configured(monkeypatch):
    from app import main as main_module

    monkeypatch.setattr(main_module, "get_engine", lambda: None)
    response = client.get("/readyz")
    assert response.status_code == 200
    assert response.json()["checks"]["database"] == "skipped"
```

Each test checks one behavior. The final two replace `get_engine()` temporarily so they can check the failure and no-database paths without changing a real database.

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

`monkeypatch` is a pytest fixture that temporarily replaces a function or value for one test.

Example:

```python
monkeypatch.setattr(
    main_module,
    "get_engine",
    lambda: None,
)
```

This replaces `main_module.get_engine` with a small function that returns `None`.

Pytest restores the original function after the test finishes, so the change does not leak into other tests.

This lets us test failure and no-database behavior without stopping PostgreSQL or breaking a real connection.

---

# 12. Add a Real Database Integration Test

**File:** `backend/tests/test_integration.py`

Create this file. It is marked as an integration test because it needs a real PostgreSQL service:

```python
import os

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.mark.integration
def test_readyz_with_real_database():
    if not os.getenv("CF_DATABASE_URL"):
        pytest.skip("CF_DATABASE_URL not set — integration test skipped")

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

This labels the test as requiring PostgreSQL.

We can select it using:

```powershell
pytest -m integration
```

### Create the test client

```python
client = TestClient(app)
```

This sends requests to FastAPI in-process; it does not start a separate API server.

### Call readiness

```python
response = client.get("/readyz")
```

This executes the real database readiness logic.

### Assert success

```python
assert body["checks"]["database"] == "ok"
```

Unlike the unit tests, this test expects a reachable PostgreSQL database and verifies that the API really runs its query.

### Important: Configure Before Import

The settings object is created when `app.config` is first imported. The test imports the application before the test function runs.

Therefore, set `CF_DATABASE_URL` before starting pytest, not after pytest has started. If the variable is missing, this example skips the integration test.

Checking the variable only decides whether to skip. The actual test still verifies the database by calling `/readyz` and expecting `"database": "ok"`.

---

# 13. Run the Tests in Three Ways

## 13.1 Unit Tests Only — No Database Required

Run from `C:\projects\CloudForge\backend`:

```powershell
pytest -v -m "not integration"
```

Expected:

```text
12 passed, 1 deselected
```

There are 12 unit/API tests in this example. The integration test is excluded by the marker:

- Six original tests.
- Six additional tests.
- One integration test is deselected.

These tests should not need Docker or PostgreSQL.

## 13.2 Integration Test — Real PostgreSQL Required

First, start the services from the repository root in one PowerShell window:

```powershell
cd C:\projects\CloudForge

docker compose up -d
```

Check that PostgreSQL is healthy:

```powershell
docker compose ps
```

In a second PowerShell window, go to the backend directory:

```powershell
cd C:\projects\CloudForge\backend
```

Set the database URL for this PowerShell session. Because pytest runs on Windows, use `localhost`:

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

When the test is finished, remove the variable from this PowerShell session:

```powershell
Remove-Item Env:CF_DATABASE_URL
```

Then stop Compose from the repository root:

```powershell
cd C:\projects\CloudForge

docker compose down
```

### Why localhost here?

The integration test runs in the Python process started from PowerShell, not inside the API container.

Compose publishes PostgreSQL's container port 5432 to your computer.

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

Start Docker Compose from the repository root:

```powershell
cd C:\projects\CloudForge

docker compose up -d
```

In the same PowerShell window, go to `backend`:

```powershell
cd backend
```

Set the host-side database URL before running pytest:

```powershell
$env:CF_DATABASE_URL = "postgresql+psycopg://cloudforge:cloudforge@localhost:5432/cloudforge"
```

Run both the unit and integration tests:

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

Create or update `backend/check.ps1` with:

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

Run it from the backend directory:

```powershell
.\check.ps1
```

## 14.1 Why Does Local Ruff Format, but CI Only Checks?

On your computer, these commands can fix issues:

```powershell
ruff format .
```

In CI, the commands only check the code; they do not edit files:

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

CI runs the unit tests without requiring PostgreSQL, which keeps the build independent of a database service.

At this checkpoint, run the integration test locally with Docker Compose as shown in Section 13.

---

# 15. Understand the Final Project Structure

After this lesson, the relevant files should look approximately like this:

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

Files such as `ci.yml`, `README.md`, and `.gitignore` came from Note 1.

Keep existing files that are not part of this lesson; do not recreate or overwrite them unnecessarily.

---

# 16. Commit and Push the Work

From the repository root:

```powershell
cd C:\projects\CloudForge
```

Stage only the files you intend to include. For example:

```powershell
git add backend/app/config.py backend/app/db.py backend/app/main.py backend/tests/test_health.py backend/tests/test_integration.py backend/pyproject.toml backend/Dockerfile backend/.dockerignore backend/check.ps1 docker-compose.yml docs/notes/note2.md
```

Review the staged file list and changes before committing:

```powershell
git status
git diff --cached --stat
git diff --cached
```

Do not stage local-only files or real secrets:

- `.venv/`
- `__pycache__/`
- `.pytest_cache/`
- Local `.env` files.
- Database files.
- Local secrets.

When the staged changes look right, commit:

```powershell
git commit -m "feat(backend): Postgres integration and containerized stack"
```

Push:

```powershell
git push
```

GitHub Actions should execute the CI workflow.

Open the repository's Actions tab and confirm that the workflow passes.

---

# 17. Common Problems and Solutions

| Problem | First thing to check |
|---|---|
| `ModuleNotFoundError: No module named 'sqlalchemy'` | From `backend/`, reinstall with `pip install -e ".[dev]"`. |
| `ModuleNotFoundError: No module named 'psycopg'` | Check the install output for `psycopg[binary]`. |
| `/readyz` says `skipped` in Docker | Check that the API service has `CF_DATABASE_URL` in `docker-compose.yml`. |
| `/readyz` says `error` in Docker | Check `docker compose ps`, the database logs, the URL, and the `postgres` hostname. |
| Connection refused on `localhost:5432` | Check that Compose is running and PostgreSQL's port is published. |
| API cannot resolve hostname `postgres` | Use `postgres` only from a service on the Compose network; host-side tests use `localhost`. |
| Docker Compose cannot find its file | Run the Compose command from the repository root. |
| API container exits immediately | Run `docker compose logs api` and read the first error. |
| PostgreSQL container exits | Run `docker compose logs postgres` and read the first error. |
| Container runs as root | Check that the Dockerfile includes `USER app`. |
| Integration test is skipped | Set `CF_DATABASE_URL` before starting pytest. |
| Integration test fails | Check that PostgreSQL is healthy and reachable at the URL you set. |
| Ruff reports formatting errors | From `backend/`, run `ruff format .`. |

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

These are foundational ideas used in backend services and containerized platforms.

---

# 19. Quick Revision Questions

Try answering these without looking at the answers.

1. What does SQLAlchemy do, and what does Psycopg do?
2. Why should the database URL come from the environment instead of being hardcoded?
3. What does `env_prefix="CF_"` do?
4. What does `str | None = None` mean?
5. What is a SQLAlchemy Engine, and when does this app create one?
6. Why can importing the app work without PostgreSQL?
7. What does `pool_pre_ping=True` help detect?
8. What does the `SELECT 1` query verify?
9. Why does `/readyz` return HTTP 503 when the database check fails?
10. What is the difference between a Docker image and a container?
11. Why use a multi-stage Docker build and a non-root user?
12. What does `.dockerignore` do?
13. Why does the API use hostname `postgres` inside Compose but `localhost` for host-side tests?
14. What are a Docker network and a named volume used for?
15. What is the difference between a unit test and an integration test?
16. What does pytest's `monkeypatch` fixture do?
17. Why must `CF_DATABASE_URL` be set before pytest starts?
18. Why can the database check be skipped in unit tests?
19. Why does CI run unit tests without PostgreSQL?
20. Why does local Ruff format files while CI only checks formatting?

## Answers

1. SQLAlchemy manages database engines and connections; Psycopg is the driver that speaks PostgreSQL's protocol.
2. Each environment can supply its own URL without placing real credentials in application code.
3. It maps fields such as `database_url` to names such as `CF_DATABASE_URL`.
4. The value may be a string or `None`, and `None` is the default.
5. The Engine manages database connectivity. This app creates it the first time `get_engine()` is called and a URL is configured.
6. Creating the Engine is lazy, so importing the application does not immediately connect to PostgreSQL.
7. It helps SQLAlchemy detect a stale connection before reusing it.
8. It verifies that the API can connect to PostgreSQL and execute a query.
9. HTTP 503 tells callers the API is not ready to handle work that depends on the database.
10. An image is the packaged template; a container is a running instance of that image.
11. Multiple stages keep build files out of the runtime image; a non-root user has fewer permissions.
12. It keeps selected files out of the Docker build context.
13. `postgres` is the service name on the Compose network; `localhost` is the host machine for tests started from PowerShell.
14. The network lets containers communicate; the volume keeps database files when the container is removed.
15. Unit tests check behavior without the real database; the integration test checks the real connection.
16. It temporarily replaces a function or value during a test and restores it afterward.
17. The settings object reads the environment when its module is imported.
18. Skipping the database lets unit tests run without an external service. Production readiness may need stricter rules.
19. It keeps CI independent of PostgreSQL and makes the fast checks easier to run.
20. Developers can fix formatting locally; CI checks formatting without changing files.

---

# 20. The One-Minute Explanation

In this checkpoint, we connected CloudForge's FastAPI backend to PostgreSQL.

We added SQLAlchemy to manage database connectivity and Psycopg as the PostgreSQL driver.

Pydantic Settings reads the database URL from `CF_DATABASE_URL`, and our database engine is created lazily so unit tests can run without PostgreSQL.

We updated `/readyz` to execute `SELECT 1`.

If no database URL exists, the database check is skipped. If PostgreSQL is available, it returns `ok`. If the connection or query fails, readiness returns HTTP 503.

We then created a multi-stage Dockerfile that installs the application and runs it as a non-root user.

Docker Compose starts the API and PostgreSQL together, waits for PostgreSQL to become healthy, and preserves database data in a named volume.

Finally, we added unit tests and a real-database integration test, then separated the two so the unit tests can run without PostgreSQL.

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

**Two flows to remember:**

- **A readiness request:** Compose supplies `CF_DATABASE_URL` to the API container → Pydantic Settings loads it → SQLAlchemy uses Psycopg to reach PostgreSQL → `/readyz` reports `ok` or `error`.
- **Verification:** Unit tests check the API without PostgreSQL; the integration test checks the real database connection; CI runs the automated code checks.

---

# 21. Save and Verify the Note

This note is saved at:

```text
C:\projects\CloudForge\docs\notes\note2.md
```

Keep it saved as UTF-8. In VS Code, use the encoding indicator at the bottom-right and choose **Save with Encoding → UTF-8** if needed.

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
