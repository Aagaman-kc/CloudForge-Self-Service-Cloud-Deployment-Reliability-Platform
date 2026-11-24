# 🚀 CLOUDFORGE — DAY 5
# Prometheus Metrics, SLO Monitoring & Deployment Safety

> **Project:** CloudForge
> **Day:** 5
> **Backend:** FastAPI
> **Database:** PostgreSQL
> **Orchestration:** Kubernetes (kind)
> **Monitoring:** Prometheus
> **Main Focus:** Observability, Reliability Engineering and SLO-Based Release Gates
> **Status:** Implemented and tested successfully

---

# 📚 TABLE OF CONTENTS

1. Day 5 Learning Objectives
2. What Are We Building?
3. Understanding Observability
4. Understanding Prometheus
5. Creating the Metrics Module
6. Understanding HTTP Middleware
7. Exposing Metrics Through FastAPI
8. Health and Readiness Checks
9. Simulating Application Failures
10. Understanding SLI, SLO and SLA
11. Understanding Error Budgets
12. Connecting FastAPI to Prometheus
13. Understanding PromQL
14. Building the Deployment Release Gate
15. Forced Deployment and Emergency Overrides
16. Testing CloudForge
17. Understanding Actual Test Results
18. Important SLO Calculation Limitation
19. Production-Level Improvements
20. Troubleshooting
21. Important Commands
22. What I Learned
23. Day 5 Completion Checklist
24. Day 6 Preview
25. Key Terminology

---

# 1. DAY 5 LEARNING OBJECTIVES

The goal of Day 5 was to make CloudForge reliability-aware.

Previously, we had an application running inside Kubernetes. However, knowing that an application is running does not necessarily mean that it is reliable.

Consider these questions:

- Is the application returning successful HTTP responses?
- How many requests are failing?
- How long does each request take?
- Is the database reachable?
- Is the application meeting its reliability target?
- Should a new deployment be allowed when the application is experiencing failures?

These questions are addressed through observability and reliability engineering.

## What we implemented

| Feature | Purpose |
|---|---|
| Prometheus metrics | Collect application performance data |
| HTTP request counter | Count successful and failed requests |
| HTTP duration histogram | Measure request latency |
| `/metrics` | Expose metrics to Prometheus |
| `/health` | Check application health |
| `/readyz` | Check application readiness |
| `/fail` | Simulate HTTP 500 failures |
| PromQL | Query application metrics |
| `/deploy` | Evaluate deployment eligibility |
| Forced deployment | Allow an emergency override with a reason |

**Main learning outcome:**

CloudForge can expose application metrics and use Prometheus data to make a basic deployment decision.

---

# 2. WHAT ARE WE BUILDING?

We are implementing a basic reliability-aware deployment system.

Imagine that a developer wants to deploy a new version of CloudForge.

Before allowing the deployment, CloudForge queries Prometheus to understand the application's recent error rate.

Based on the result, the release gate makes a decision.

## Architecture

    Developer
        |
        v
    POST /deploy
        |
        v
    CloudForge FastAPI
        |
        v
    Query Prometheus
        |
        v
    Execute PromQL
        |
        v
    Calculate Error Rate
        |
        v
    Evaluate Release Policy
        |
        +-------------------+
        |                   |
        v                   v
    Allow Release       Block Release
        |                   |
        v                   v
    HTTP 200             HTTP 409

If a deployment is blocked, an emergency override can be requested.

    Release Blocked
          |
          v
    Force Enabled?
          |
       +--+--+
       |     |
      Yes    No
       |     |
       v     v
    Reason   Remain
    Provided? Blocked
       |
     +-+--+
     |    |
    Yes   No
     |    |
     v    v
    Allow  Remain
    Override Blocked

This is a simplified version of a release safety mechanism used in reliability-focused engineering platforms.

---

# 3. UNDERSTANDING OBSERVABILITY

## 3.1 What is observability?

Observability is the ability to understand the internal condition of a system by examining the information it produces.

In distributed systems, applications run across multiple components:

- Containers
- Kubernetes Pods
- Nodes
- Databases
- Networks
- External services

When something breaks, we need information to understand what happened.

Observability helps us investigate these problems.

## 3.2 The three pillars of observability

### 1. Metrics

Metrics are numerical measurements collected over time.

Examples:

- Total HTTP requests: 1,500
- HTTP 500 errors: 25
- CPU usage: 65%
- Memory usage: 72%
- Request duration: 0.15 seconds

Metrics help answer:

- How many requests are arriving?
- How many requests are failing?
- Is latency increasing?
- Is CPU usage unusually high?

Prometheus is commonly used for collecting and querying metrics.

### 2. Logs

Logs are timestamped records of events.

Example:

    2026-11-24 10:30:00 INFO Application started
    2026-11-24 10:31:10 INFO Request received
    2026-11-24 10:31:12 ERROR Database connection failed

Logs help us understand what happened at a particular moment.

### 3. Traces

Distributed traces show how a request travels through multiple services.

Example:

    User Request
         |
         v
    API Gateway
         |
         v
    FastAPI Backend
         |
         v
    Database
         |
         v
    Response

A trace helps identify which component caused a delay.

## Remember

| Pillar | Main question |
|---|---|
| Metrics | How much? How often? How fast? |
| Logs | What happened? |
| Traces | Where did the request spend time? |

---

# 4. UNDERSTANDING PROMETHEUS

Prometheus is an open-source monitoring and alerting system.

It collects numerical time-series data from applications and infrastructure.

A time series is a sequence of measurements recorded over time.

Example:

| Time | HTTP Requests |
|---|---:|
| 10:00 | 100 |
| 10:01 | 150 |
| 10:02 | 190 |
| 10:03 | 250 |

Prometheus collects these measurements and helps us understand application behavior.

## 4.1 What is a Counter?

A Counter is a metric that only increases.

Example:

    cloudforge_http_requests_total 100

After another request:

    cloudforge_http_requests_total 101

Counters are useful for:

- Total HTTP requests
- Total failed requests
- Total database queries
- Total application errors

A counter can reset when its application process restarts.

Prometheus functions such as `rate()` account for counter resets when calculating rates.

## 4.2 What is a Gauge?

A Gauge represents a value that can increase or decrease.

Example:

    cloudforge_active_connections 10

Later:

    cloudforge_active_connections 7

Useful for:

- CPU usage
- Memory usage
- Active connections
- Queue size

## 4.3 What is a Histogram?

A Histogram measures the distribution of observations.

For example, it can measure how long HTTP requests take.

Suppose we receive these request durations:

- 0.01 seconds
- 0.02 seconds
- 0.08 seconds
- 0.15 seconds
- 0.50 seconds

A histogram groups observations into configured buckets.

This helps us understand latency distributions.

### Histogram metrics

| Metric | Meaning |
|---|---|
| `_bucket` | Number of observations up to a bucket boundary |
| `_count` | Total number of observations |
| `_sum` | Sum of all observed values |

Example:

    cloudforge_http_request_duration_seconds_count{
        method="GET",
        path="/health"
    } 11

This means 11 requests were observed for that endpoint by the application process exposing these metrics.

---

# 5. CREATING THE METRICS MODULE

We separated metric definitions from the main application.

File structure:

    backend/
    └── app/
        ├── __init__.py
        ├── main.py
        ├── db.py
        └── metrics.py

## 5.1 Why create a separate metrics.py?

Without a separate module, all metric definitions would be placed inside `main.py`.

As the application grows, that file would become harder to maintain.

Instead, we keep metric definitions in one place and import them wherever required.

## 5.2 metrics.py implementation

    from prometheus_client import Counter, Histogram


    # Total application health checks
    HEALTH_CHECKS_TOTAL = Counter(
        "cloudforge_health_checks_total",
        "Total number of health check requests",
    )


    # Total HTTP requests, grouped by method, path, and status class
    HTTP_REQUESTS_TOTAL = Counter(
        "cloudforge_http_requests_total",
        "Total HTTP requests handled by CloudForge",
        ["method", "path", "status_class"],
    )


    # HTTP request duration in seconds
    HTTP_REQUEST_DURATION = Histogram(
        "cloudforge_http_request_duration_seconds",
        "HTTP request processing duration in seconds",
        ["method", "path"],
        buckets=(
            0.005,
            0.01,
            0.025,
            0.05,
            0.1,
            0.25,
            0.5,
            1.0,
            2.5,
            5.0,
        ),
    )

## 5.3 Understanding labels

Labels allow us to divide a metric into different categories.

Consider:

    HTTP_REQUESTS_TOTAL = Counter(
        "cloudforge_http_requests_total",
        "Total HTTP requests handled by CloudForge",
        ["method", "path", "status_class"],
    )

The three labels are:

- `method`
- `path`
- `status_class`

Prometheus can distinguish:

    GET /health 2xx
    GET /fail 5xx
    POST /deploy 2xx
    POST /deploy 4xx

This is much more useful than maintaining one counter for all requests.

### Important concept: Cardinality

Every unique combination of label values creates a separate time series.

Avoid labels containing unlimited values, such as:

- User IDs
- Random request IDs
- Full URLs containing arbitrary query parameters
- Email addresses

For CloudForge, using the normalized route path is preferable to using arbitrary user-provided values.

---

# 6. UNDERSTANDING HTTP MIDDLEWARE

## 6.1 What is middleware?

Middleware is code that executes around the request-response process.

Think of middleware as a layer between the incoming request and the endpoint.

    Incoming Request
          |
          v
    HTTP Middleware
          |
          v
    FastAPI Route
          |
          v
    Route Response
          |
          v
    HTTP Middleware
          |
          v
    Outgoing Response

Middleware can be used for:

- Authentication
- Request logging
- Metrics collection
- Request timing
- Security headers
- Request tracing

## 6.2 Our CloudForge middleware

Implemented in `backend/app/main.py`.

    @app.middleware("http")
    async def record_http_metrics(request: Request, call_next):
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

## 6.3 Understanding the code

### Step 1: Record starting time

    start = time.time()

We record when request processing starts.

### Step 2: Execute the endpoint

    response = await call_next(request)

FastAPI processes the request and returns a response.

### Step 3: Calculate duration

    duration = time.time() - start

We calculate how long the request took.

### Step 4: Determine the HTTP status class

    status_class = f"{response.status_code // 100}xx"

Examples:

| HTTP status | Status class |
|---|---|
| 200 | 2xx |
| 201 | 2xx |
| 400 | 4xx |
| 404 | 4xx |
| 409 | 4xx |
| 500 | 5xx |
| 503 | 5xx |

### Step 5: Increment request counter

    HTTP_REQUESTS_TOTAL.labels(
        status_class=status_class,
        method=request.method,
        path=request.url.path,
    ).inc()

This increases the counter for the corresponding request category.

### Step 6: Observe request duration

    HTTP_REQUEST_DURATION.labels(
        method=request.method,
        path=request.url.path,
    ).observe(duration)

This records the request duration in the histogram.

### Step 7: Return the response

    return response

The original HTTP response goes back to the client.

### Important note

This basic middleware records responses successfully returned by `call_next`.

For production, exception handling should also be considered so unexpected application exceptions are measured consistently.

---

# 7. EXPOSING METRICS THROUGH FASTAPI

Prometheus needs an endpoint from which it can retrieve application metrics.

We implemented:

    from prometheus_client import CONTENT_TYPE_LATEST, generate_latest


    @app.get("/metrics")
    def metrics() -> Response:
        return Response(
            content=generate_latest(),
            media_type=CONTENT_TYPE_LATEST,
        )

## 7.1 What does generate_latest() do?

`generate_latest()` collects registered metrics and formats them in Prometheus exposition format.

## 7.2 Why do we need CONTENT_TYPE_LATEST?

`CONTENT_TYPE_LATEST` provides the appropriate content type for the Prometheus metrics response.

## 7.3 Test the endpoint

    curl.exe -s http://cloudforge.localhost/metrics

Filter only CloudForge HTTP metrics:

    curl.exe -s http://cloudforge.localhost/metrics |
        Select-String "cloudforge_http"

Expected output includes:

    # HELP cloudforge_http_requests_total Total HTTP requests handled by CloudForge
    # TYPE cloudforge_http_requests_total counter

    cloudforge_http_requests_total{
        method="GET",
        path="/health",
        status_class="2xx"
    } 11.0

### What does this prove?

It proves that:

1. FastAPI is exposing the metrics endpoint.
2. The Prometheus client is registered.
3. HTTP request counters are being updated.
4. Request duration histograms are being updated.

It does not, by itself, prove that Prometheus has successfully scraped the endpoint.

---

# 8. HEALTH AND READINESS CHECKS

CloudForge has two important endpoints.

## 8.1 /health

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

Purpose:

Checks whether the application process can respond.

Test:

    curl.exe -i http://cloudforge.localhost/health

Expected:

    HTTP/1.1 200 OK

## 8.2 /readyz

The readiness endpoint checks whether the application is ready to serve traffic.

Our implementation checks the database when a database engine is configured.

Simplified flow:

    /readyz
       |
       v
    Is DB configured?
       |
       +----------------+
       |                |
      NO               YES
       |                |
       v                v
    Skipped         Connect to DB
                        |
                   +----+----+
                   |         |
                Success   Failure
                   |         |
                   v         v
                 Ready    Not Ready

## 8.3 Difference between health and readiness

| Endpoint | Purpose |
|---|---|
| `/health` | Is the application responding? |
| `/readyz` | Can the application serve traffic? |

Kubernetes uses probes to make decisions about application containers.

### Liveness probe

Determines whether a container should be restarted.

### Readiness probe

Determines whether a Pod should receive traffic.

### Startup probe

Allows a slow-starting application enough time to initialize before other probes take effect.

These probes serve different purposes and should not be treated as interchangeable.

---

# 9. SIMULATING APPLICATION FAILURES

To test the release gate, we need to generate failures intentionally.

We implemented:

    @app.get("/fail")
    def fail(enabled: bool = False) -> JSONResponse:
        """Returns 200 normally, 500 when ?enabled=true."""

        if enabled:
            return JSONResponse(
                content={"error": "simulated failure"},
                status_code=500,
            )

        return JSONResponse(
            content={"ok": True}
        )

## 9.1 Normal request

    curl.exe -i http://cloudforge.localhost/fail

Expected:

    HTTP/1.1 200 OK

## 9.2 Simulate a failure

    curl.exe -i "http://cloudforge.localhost/fail?enabled=true"

Expected:

    HTTP/1.1 500 Internal Server Error

Response:

    {
        "error": "simulated failure"
    }

## 9.3 Generate multiple failures

PowerShell:

    1..100 | ForEach-Object {
        curl.exe -s -o NUL "http://cloudforge.localhost/fail?enabled=true"
    }

This sends 100 requests to the failure endpoint.

`-o NUL` discards the response body.

The requests still reach the application and should be counted by the middleware.

### Why simulate failures?

This helps us test:

- Prometheus metrics collection
- HTTP 5xx counters
- Error-rate calculations
- Release-gate behavior
- Emergency deployment overrides

This is controlled failure simulation, not a real infrastructure outage.

---

# 10. UNDERSTANDING SLI, SLO AND SLA

These three terms are fundamental to Site Reliability Engineering (SRE).

## 10.1 SLI — Service Level Indicator

An SLI is a measurement of a service's actual performance or reliability.

Examples:

- Request success rate
- Request latency
- Availability
- Error rate

For CloudForge, we use HTTP request success rate as an example SLI.

## 10.2 SLO — Service Level Objective

An SLO is the reliability target we want the service to achieve.

For example:

    Availability SLO = 99.5%

This means we want 99.5% of eligible requests to succeed during the defined measurement period.

## 10.3 SLA — Service Level Agreement

An SLA is a formal agreement between a service provider and its customer.

It may define:

- Availability commitments
- Support obligations
- Service credits
- Contractual consequences

## 10.4 Difference

| Term | Meaning | Example |
|---|---|---|
| SLI | What we measure | Successful request percentage |
| SLO | Our reliability target | 99.5% success |
| SLA | Formal customer commitment | Contractual uptime guarantee |

### Remember

SLI = Measurement

SLO = Target

SLA = Agreement

---

# 11. UNDERSTANDING ERROR BUDGETS

An error budget is the amount of unreliability a service can tolerate while still meeting its SLO.

Suppose:

    SLO = 99.5%

Then:

    Allowed Error Rate = 100% - 99.5%

    Allowed Error Rate = 0.5%

This means that 0.5% of eligible requests may fail during the defined SLO period.

## 11.1 Example with 100,000 requests

Suppose the service receives:

    Total Requests = 100,000

With a 99.5% success target:

    Allowed Failed Requests = 100,000 × 0.005

    Allowed Failed Requests = 500

Therefore, the service can experience up to 500 failed eligible requests during that measurement period while remaining at the target.

## 11.2 Error budget remaining

Suppose the allowed failures are:

    500

And actual failures are:

    100

Then:

    Remaining Error Budget = 500 - 100

    Remaining Error Budget = 400

Percentage remaining:

    (400 / 500) × 100 = 80%

The remaining error budget is 80%.

## 11.3 Why error budgets matter

Error budgets help balance:

- Product development
- Deployment frequency
- Reliability
- Operational risk

When the service is healthy and has sufficient error budget, teams can continue deploying.

When the error budget is exhausted, teams may slow or pause risky deployments and prioritize reliability work.

---

# 12. CONNECTING FASTAPI TO PROMETHEUS

CloudForge queries Prometheus through its HTTP API.

We configured:

    PROMETHEUS_URL = os.getenv(
        "CF_PROMETHEUS_URL",
        "http://kube-prometheus-stack-prometheus.monitoring.svc.cluster.local:9090",
    )

This is the in-cluster Kubernetes Service address used by CloudForge.

Understanding the address:

| Part | Meaning |
|---|---|
| `kube-prometheus-stack-prometheus` | Prometheus Service name |
| `monitoring` | Kubernetes namespace |
| `svc.cluster.local` | Kubernetes service DNS domain |
| `9090` | Prometheus HTTP port |

The address allows the API Pod to communicate with Prometheus inside the Kubernetes cluster.

## 12.1 Why use an environment variable?

    os.getenv("CF_PROMETHEUS_URL", "default-url")

This allows the Prometheus address to be changed without modifying application code.

Different environments can use different Prometheus endpoints.

For example:

- Local development
- Kind Kubernetes cluster
- AWS EKS
- Production environment

---

# 13. UNDERSTANDING PROMQL

PromQL stands for Prometheus Query Language.

It is used to query and analyze metrics stored in Prometheus.

## 13.1 Understanding rate()

Consider:

    rate(cloudforge_http_requests_total[5m])

This calculates the average per-second increase of a counter over the last five minutes.

Why do we need `rate()`?

A counter gives us a cumulative value.

For example:

    100
    120
    150
    190

The counter tells us the total number of requests, but not directly how quickly requests are arriving.

`rate()` calculates the average increase per second.

## 13.2 Querying failed requests

    sum(
        rate(
            cloudforge_http_requests_total{
                status_class="5xx"
            }[5m]
        )
    )

This calculates the total per-second rate of HTTP 5xx responses over five minutes.

## 13.3 Querying all requests

    sum(
        rate(
            cloudforge_http_requests_total[5m]
        )
    )

This calculates the total per-second rate of all HTTP requests over five minutes.

## 13.4 Calculating error rate

    sum(
        rate(
            cloudforge_http_requests_total{
                status_class="5xx"
            }[5m]
        )
    )
    /
    sum(
        rate(
            cloudforge_http_requests_total[5m]
        )
    )

This calculates:

    Error Rate = Failed Request Rate / Total Request Rate

Example:

    Failed Request Rate = 2 requests/second

    Total Request Rate = 100 requests/second

    Error Rate = 2 / 100

    Error Rate = 0.02

    Error Rate = 2%

### Important distinction

This query calculates a recent five-minute error ratio.

It does not automatically calculate the remaining error budget for a 30-day SLO period.

These are different measurements.

---

# 14. BUILDING THE DEPLOYMENT RELEASE GATE

We implemented a release-gate endpoint:

    POST /deploy

Its purpose is to evaluate whether a deployment should be allowed based on Prometheus data.

## 14.1 Configuration

    SLO_TARGET = 0.995

    ERROR_BUDGET_THRESHOLD_PCT = 10.0

Meaning:

- SLO target: 99.5%
- Allowed error ratio: 0.5%
- Configured release threshold: 10% remaining budget

## 14.2 Querying Prometheus with HTTPX

We added HTTPX to `pyproject.toml`:

    "httpx>=0.27",

HTTPX is a Python HTTP client.

It allows our FastAPI application to send HTTP requests to Prometheus.

Our implementation:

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

### Understanding the code

1. Create an asynchronous HTTP client.
2. Send a request to Prometheus.
3. Pass the PromQL query as a URL parameter.
4. Wait for the HTTP response.
5. Raise an exception if the HTTP request fails.
6. Parse the returned JSON.
7. Extract the Prometheus result.
8. Convert the result into a Python float.

### Why asynchronous HTTP?

FastAPI supports asynchronous request handling.

Using an asynchronous HTTP client allows the application to wait for Prometheus without blocking the event loop in the same way a synchronous request would.

### Why a timeout?

    timeout=5.0

Prevents the request from waiting indefinitely if Prometheus becomes unavailable or responds too slowly.

---

# 15. IMPLEMENTING THE RELEASE GATE

The current implementation uses:

    SLO_TARGET = 0.995
    ERROR_BUDGET_THRESHOLD_PCT = 10.0

The release gate:

1. Queries Prometheus.
2. Retrieves the recent 5xx error rate.
3. Compares the result against the configured allowed error rate.
4. Calculates a value named `budget_remaining_pct`.
5. Allows or blocks deployment based on the threshold.
6. Supports an override with a reason.

### Current calculation

    allowed_error_rate = 1.0 - SLO_TARGET

    used_fraction = (
        error_rate / allowed_error_rate
        if allowed_error_rate > 0
        else 0.0
    )

    budget_remaining_pct = max(
        0.0,
        (1.0 - used_fraction) * 100.0
    )

### Understanding the intention

With a 99.5% SLO:

    Allowed Error Rate = 0.005

The implementation compares the current five-minute error ratio against this 0.005 value.

If the calculated remaining percentage is below 10%, deployment is blocked unless a valid forced override is supplied.

### Release decision

    if budget_remaining_pct < ERROR_BUDGET_THRESHOLD_PCT:

        if force and reason:
            # Allow emergency deployment

        else:
            # Return HTTP 409

    else:
        # Allow deployment

### Important

This is currently a demonstration release gate based on a short-window error ratio.

The variable `budget_remaining_pct` is not yet a mathematically correct rolling-period error-budget measurement.

Section 18 explains why and how we should improve it.

---

# 16. FORCED DEPLOYMENT AND EMERGENCY OVERRIDE

Sometimes an urgent production fix must be deployed even when reliability is below the normal threshold.

For example:

- A critical security vulnerability must be fixed.
- A severe production bug must be corrected.
- A database migration issue requires an urgent patch.
- A critical service recovery deployment is necessary.

For these situations, CloudForge supports a forced override.

## 16.1 Normal deployment

    POST /deploy

If the release policy permits deployment:

    HTTP 200 OK

Example response:

    {
        "status": "deploy_allowed",
        "budget_remaining_pct": 100.0,
        "current_error_rate": 0.0
    }

## 16.2 Blocked deployment

When the configured threshold is breached:

    HTTP 409 Conflict

Example response:

    {
        "error": "error_budget_exhausted",
        "reason": "Error budget below threshold",
        "budget_remaining_pct": 5.0,
        "current_error_rate": 0.00475,
        "current_slo_target": 0.995
    }

## 16.3 Forced deployment

A forced deployment requires:

- `force=true`
- A non-empty reason

Example:

    POST /deploy?force=true&reason=hotfix-critical-bug

Expected response when the override condition is met:

    {
        "status": "deploy_allowed_forced",
        "reason": "hotfix-critical-bug",
        "budget_remaining_pct": 0.0,
        "current_error_rate": 0.379425
    }

### Why require a reason?

A forced deployment should be auditable.

The reason helps explain why a release was permitted despite a reliability warning.

### Production consideration

A query parameter is acceptable for a learning demonstration.

In a real deployment platform, an override should also require:

- Authentication
- Authorization
- An authorized operator role
- An audit record
- A deployment identity
- A timestamp
- A documented approval policy

---

# 17. TESTING CLOUDFORGE

After implementing the metrics and release gate, we rebuilt and deployed the application.

The deployment successfully rolled out.

## 17.1 Verify Kubernetes rollout

    kubectl rollout status deployment/cloudforge-production-api -n cloudforge-system

Expected:

    deployment "cloudforge-production-api" successfully rolled out

This confirms that Kubernetes completed the deployment rollout.

## 17.2 Generate successful requests

PowerShell:

    1..30 | ForEach-Object {
        curl.exe -s -o NUL http://cloudforge.localhost/health
    }

This sends 30 HTTP requests to `/health`.

## 17.3 Inspect application metrics

    curl.exe -s http://cloudforge.localhost/metrics |
        Select-String "cloudforge_http"

Observed output included:

    cloudforge_http_requests_total{
        method="GET",
        path="/readyz",
        status_class="2xx"
    } 5.0

    cloudforge_http_requests_total{
        method="GET",
        path="/metrics",
        status_class="2xx"
    } 2.0

    cloudforge_http_requests_total{
        method="GET",
        path="/health",
        status_class="2xx"
    } 11.0

The histogram metrics were also exposed successfully.

This confirmed that the application metrics were working.

Note: The counts in this response belong to the process serving that particular `/metrics` request. They are not necessarily the total across all Kubernetes replicas.

## 17.4 Test the initial release gate

Command:

    curl.exe -s -w "`nHTTP: %{http_code}`n" -X POST http://cloudforge.localhost/deploy

Observed:

    {
        "status": "deploy_allowed",
        "budget_remaining_pct": 100.0,
        "current_error_rate": 0.0
    }

    HTTP: 200

Interpretation:

The Prometheus query returned an error rate of zero at the time of the request.

The release gate allowed deployment.

## 17.5 Generate 100 failures

Command:

    1..100 | ForEach-Object {
        curl.exe -s -o NUL "http://cloudforge.localhost/fail?enabled=true"
    }

This generated 100 simulated HTTP 500 responses.

## 17.6 Test deployment again

After the first failure batch, the release gate still returned:

    {
        "status": "deploy_allowed",
        "budget_remaining_pct": 100.0,
        "current_error_rate": 0.0
    }

    HTTP: 200

This was an important discovery.

It showed that sending requests to the application did not necessarily mean Prometheus had already collected the corresponding metrics.

Possible explanations include:

- Prometheus scrape timing.
- Prometheus target configuration.
- Metrics being exposed by different application replicas.
- Query data not yet being available.

This result must be investigated rather than assuming that the failure endpoint or middleware is broken.

## 17.7 Generate another failure batch

Command:

    1..100 | ForEach-Object {
        curl.exe -s -o NUL "http://cloudforge.localhost/fail?enabled=true"
    }

## 17.8 Test forced deployment

Command:

    curl.exe -s -w "`nHTTP: %{http_code}`n" -X POST "http://cloudforge.localhost/deploy?force=true&reason=hotfix-critical-bug"

Observed response:

    {
        "status": "deploy_allowed_forced",
        "reason": "hotfix-critical-bug",
        "budget_remaining_pct": 0.0,
        "current_error_rate": 0.379425
    }

    HTTP: 200

This demonstrated that the forced override path was executed.

The current error-rate result was 0.379425, or approximately 37.94%.

The release gate calculated the remaining value as zero and accepted the forced override because a reason was supplied.

---

# 18. IMPORTANT SLO CALCULATION LIMITATION

This is one of the most important lessons from Day 5.

The current release-gate implementation uses:

    error_rate = five_minute_error_rate

It then compares that value against:

    allowed_error_rate = 0.005

This is useful for demonstrating a basic release decision, but it is not a proper rolling-period error-budget calculation.

## 18.1 Why is this incorrect?

An error budget is based on the total allowed failures over a defined SLO period.

For example:

    SLO Period = 30 days

    SLO Target = 99.5%

    Total Eligible Requests = 1,000,000

    Allowed Failures = 1,000,000 × 0.005

    Allowed Failures = 5,000

If 1,000 requests have failed:

    Remaining Failures = 5,000 - 1,000

    Remaining Budget = 4,000

    Remaining Budget Percentage = 80%

This is a proper error-budget calculation based on the defined measurement period.

## 18.2 Why a five-minute error rate is different

Consider:

    Five-minute error rate = 2%

This tells us that 2% of requests failed during the recent measurement window.

It does not tell us how much of the entire 30-day error budget has been consumed.

To calculate actual budget consumption, we need a consistent SLO measurement period and eligible request counts.

## 18.3 Correct conceptual formula

    Allowed Failures =
        Total Eligible Requests × Allowed Error Ratio

    Remaining Failures =
        Allowed Failures - Actual Failed Requests

    Remaining Budget Percentage =
        (Remaining Failures / Allowed Failures) × 100

The calculation should be performed over the defined SLO period.

## 18.4 Another important problem: No telemetry

The current `_query_prometheus()` function returns:

    0.0

when Prometheus returns an empty result.

This can be dangerous.

An empty result does not necessarily mean that the application has zero errors.

It may mean:

- Prometheus has not scraped the target.
- The metric does not exist.
- The query returned no matching time series.
- There is insufficient data.

A production release gate should distinguish:

1. A measured error rate of zero.
2. No available metric data.
3. Prometheus being unavailable.
4. Invalid or incomplete telemetry.

For production, insufficient telemetry should normally fail closed rather than automatically allowing deployment.

### Key lesson

Zero errors and zero available data are not the same thing.

---

# 19. PRODUCTION-LEVEL IMPROVEMENTS

The current implementation is a learning version.

Before calling it production-ready, we should improve several areas.

## 19.1 Use a real rolling-period error budget

Instead of estimating remaining budget from a five-minute rate, calculate the error budget over a defined SLO window.

For example:

    30-day SLO window

Use eligible requests and failed requests over that same window.

## 19.2 Add minimum telemetry requirements

Do not calculate reliability when there is insufficient traffic or missing metrics.

A release gate should distinguish:

- No requests
- Missing metrics
- Zero errors
- Prometheus failure

## 19.3 Use proper HTTP exception instrumentation

The current middleware should be improved to account for unexpected exceptions.

This ensures that failed requests are not silently omitted from HTTP metrics.

## 19.4 Add latency-based SLOs

Availability is not the only measure of reliability.

For example:

    95% of requests should complete within 300 milliseconds.

This introduces a latency-based SLO.

Prometheus histograms can help calculate latency percentiles and threshold compliance.

## 19.5 Add authentication to deployment operations

The `/deploy` endpoint should not be freely accessible in a production environment.

It should require authentication and appropriate deployment permissions.

## 19.6 Add audit logging

Every deployment decision should record:

- Deployment request identity
- Decision
- Current reliability measurement
- Reason for rejection
- Override reason
- Timestamp
- Operator identity

## 19.7 Improve release policies

Eventually, CloudForge should support:

- Error-budget thresholds
- Burn-rate alerts
- Latency SLOs
- Minimum traffic requirements
- Deployment approvals
- Emergency overrides
- Deployment history
- Rollback recommendations

---

# 20. TROUBLESHOOTING

## Problem 1: ModuleNotFoundError: No module named 'app.metrics'

Cause:

The metrics module was missing from the application image or the Docker build context.

Solution:

Verify the file exists:

    Get-ChildItem .\backend\app

Expected:

    metrics.py
    main.py
    db.py

Verify the import locally:

    python -c "import sys; sys.path.insert(0, 'backend'); from app.metrics import HTTP_REQUESTS_TOTAL; print('Import OK')"

Rebuild the image:

    docker build -t cloudforge-api:latest ./backend

## Problem 2: Prometheus query returns zero

Possible causes:

- Prometheus has not scraped the application yet.
- Prometheus is scraping a different target.
- Metrics are exposed only on a particular Pod.
- The query does not match the actual metric labels.

Investigate Prometheus targets and verify that all expected API Pods are being scraped.

## Problem 3: Metrics are missing

Check the application endpoint:

    curl.exe -s http://cloudforge.localhost/metrics

Check Pod status:

    kubectl get pods -n cloudforge-system

Inspect logs:

    kubectl logs -n cloudforge-system <POD_NAME>

## Problem 4: Deployment is not updating

Check rollout:

    kubectl rollout status deployment/cloudforge-production-api -n cloudforge-system

Check Pods:

    kubectl get pods -n cloudforge-system

Check the deployment image:

    kubectl get deployment cloudforge-production-api -n cloudforge-system -o yaml

Remember:

CloudForge uses GitOps concepts with ArgoCD.

If ArgoCD manages a Deployment, manual Kubernetes changes may be reconciled back to the desired Git state.

For durable changes, update the Git-managed manifests or Helm values.

---

# 21. IMPORTANT COMMANDS REFERENCE

## Kubernetes

Check deployments:

    kubectl get deployments -n cloudforge-system

Check Pods:

    kubectl get pods -n cloudforge-system

Check rollout:

    kubectl rollout status deployment/cloudforge-production-api -n cloudforge-system

Restart deployment:

    kubectl rollout restart deployment/cloudforge-production-api -n cloudforge-system

View application logs:

    kubectl logs deployment/cloudforge-production-api -n cloudforge-system

## Application health

    curl.exe -i http://cloudforge.localhost/health

    curl.exe -i http://cloudforge.localhost/readyz

## Metrics

    curl.exe -s http://cloudforge.localhost/metrics

Filter HTTP metrics:

    curl.exe -s http://cloudforge.localhost/metrics |
        Select-String "cloudforge_http"

## Failure simulation

    curl.exe -i "http://cloudforge.localhost/fail?enabled=true"

Generate 100 failures:

    1..100 | ForEach-Object {
        curl.exe -s -o NUL "http://cloudforge.localhost/fail?enabled=true"
    }

## Deployment release gate

Normal deployment:

    curl.exe -i -X POST http://cloudforge.localhost/deploy

Forced deployment:

    curl.exe -i -X POST "http://cloudforge.localhost/deploy?force=true&reason=hotfix-critical-bug"

---

# 22. WHAT I LEARNED

By completing Day 5, I learned:

## Observability

- What observability means.
- The three pillars: metrics, logs and traces.
- Why application monitoring is important.

## Prometheus

- What Prometheus does.
- How counters work.
- How gauges work.
- How histograms work.
- How labels organize metrics.
- Why metric cardinality matters.

## FastAPI

- How to create a dedicated metrics module.
- How to use HTTP middleware.
- How to measure request duration.
- How to count successful and failed HTTP requests.
- How to expose Prometheus-compatible metrics.

## Kubernetes

- Difference between health and readiness checks.
- How application metrics are exposed from Pods.
- Why multiple replicas have separate in-memory metric registries.
- Why Prometheus needs to scrape individual targets.

## Reliability Engineering

- What SLI means.
- What SLO means.
- What SLA means.
- How error budgets work.
- Why error budgets influence deployment decisions.
- Why a short-window error rate is not the same as a rolling-period error budget.

## Deployment Safety

- How FastAPI communicates with Prometheus using HTTPX.
- How PromQL queries application metrics.
- How to implement a basic release gate.
- How HTTP 409 can represent a blocked deployment.
- How emergency overrides can be implemented.
- Why missing telemetry must not be treated as zero errors.

---

# 23. DAY 5 COMPLETION CHECKLIST

## Application metrics

- [x] Created `backend/app/metrics.py`.
- [x] Implemented health-check counter.
- [x] Implemented HTTP request counter.
- [x] Implemented HTTP request duration histogram.
- [x] Added HTTP middleware.
- [x] Implemented `/metrics`.
- [x] Verified metrics output.

## Health and failure simulation

- [x] Verified `/health`.
- [x] Verified `/readyz` metrics.
- [x] Implemented `/fail`.
- [x] Generated simulated HTTP 500 failures.

## Prometheus integration

- [x] Added HTTPX dependency.
- [x] Configured Prometheus service URL.
- [x] Implemented asynchronous Prometheus query function.
- [x] Implemented a basic error-rate query.

## Deployment release gate

- [x] Implemented `POST /deploy`.
- [x] Added SLO configuration.
- [x] Added release threshold.
- [x] Implemented deployment-allowed response.
- [x] Implemented forced deployment response.
- [x] Added mandatory override reason.
- [x] Successfully rolled out the Kubernetes deployment.
- [x] Tested the release gate.

## Remaining improvements

- [ ] Implement mathematically correct rolling-period error budgets.
- [ ] Distinguish missing telemetry from zero errors.
- [ ] Verify Prometheus scrapes every API replica.
- [ ] Add proper exception instrumentation.
- [ ] Add latency-based SLOs.
- [ ] Add deployment authentication.
- [ ] Add deployment audit logs.
- [ ] Integrate release decisions with actual deployment execution.

---

# 24. DAY 6 PREVIEW

The next step is to make CloudForge more intelligent and operationally useful.

Potential Day 6 focus:

## Prometheus Queries, SLO Accuracy and Alerting

Topics:

1. Inspect Prometheus targets.
2. Understand ServiceMonitor and PodMonitor.
3. Verify all API replicas are scraped.
4. Write more advanced PromQL queries.
5. Calculate a proper rolling-period error budget.
6. Understand error-budget burn rate.
7. Implement recording rules.
8. Create Prometheus alerting rules.
9. Understand alert severity.
10. Connect reliability signals to deployment decisions.

### Target architecture

    CloudForge API
          |
          v
    Application Metrics
          |
          v
    Prometheus Scraping
          |
          v
    Time-Series Storage
          |
          v
    PromQL + Recording Rules
          |
          v
    SLO Calculation
          |
          v
    Error Budget + Burn Rate
          |
          v
    Release Gate + Alerting

The objective is to move from a basic demonstration to a more realistic reliability engineering platform.

---

# 25. KEY TERMINOLOGY

| Term | Beginner-Friendly Meaning |
|---|---|
| Observability | Understanding system behavior from its outputs |
| Metrics | Numerical measurements |
| Logs | Records of events |
| Traces | Request journeys through services |
| Prometheus | Monitoring and time-series database |
| Counter | Metric that increases over time |
| Gauge | Metric that can increase or decrease |
| Histogram | Metric that measures distributions |
| Middleware | Code that runs around request processing |
| Scraping | Prometheus collecting metrics from a target |
| PromQL | Prometheus Query Language |
| SLI | Actual reliability measurement |
| SLO | Desired reliability target |
| SLA | Formal service agreement |
| Error Budget | Allowed unreliability within an SLO period |
| Error Rate | Fraction of requests that fail |
| Latency | Time taken to process a request |
| Burn Rate | Speed at which an error budget is being consumed |
| Release Gate | Policy that determines whether deployment is allowed |
| HTTP 409 | Conflict response |
| HTTP 500 | Internal server error |
| HTTP 503 | Service unavailable |
| GitOps | Managing infrastructure and application state through Git |
| Rollout | Kubernetes process of updating application Pods |

---

# 🎯 FINAL DAY 5 TAKEAWAY

Day 5 introduced an important shift in CloudForge.

Previously, the primary question was:

    Is the application running?

Now we are asking:

    Is the application reliable?

    How many requests are failing?

    How long are requests taking?

    Is Prometheus collecting useful metrics?

    Should a deployment be allowed?

This is the foundation of reliability engineering.

**CloudForge is progressing from a basic Kubernetes application toward an observability-aware, reliability-driven deployment platform.**