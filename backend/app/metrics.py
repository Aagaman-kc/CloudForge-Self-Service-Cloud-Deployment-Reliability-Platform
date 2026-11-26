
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
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0),
)
