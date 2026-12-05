# ADR-0002: In-Process Background Reconciler

- Status: Accepted for the current project
- Date: 2026-01-01

## Context

CloudForge needs background processing for tasks such as deployment status tracking, SLO sampling, and time-based cleanup.

A separate distributed worker system would introduce additional infrastructure and operational complexity.

## Decision

Use background asyncio tasks managed through the FastAPI application lifecycle for the current implementation.

## Alternatives Considered

- Celery with Redis.
- ARQ with Redis.
- A separate worker service.
- Kubernetes Jobs or CronJobs for selected tasks.

## Reasons

- Keeps the initial architecture relatively simple.
- Avoids introducing another mandatory infrastructure dependency.
- Supports the current portfolio project's development scope.
- Allows background processing to be demonstrated alongside the API.

## Consequences

Positive:

- Fewer infrastructure components.
- Simpler local development.
- Easier initial deployment and debugging.

Limitations:

- Tasks are tied to the application process lifecycle.
- Multiple API replicas may execute overlapping work.
- In-memory coordination is not sufficient for distributed execution.
- A process restart can interrupt in-progress tasks.

## Future Improvements

For horizontal scaling, introduce distributed coordination using PostgreSQL advisory locks or a dedicated worker system.

The worker architecture should prevent duplicate reconciliation and unsafe concurrent operations.
