# ADR-0001: FastAPI + Python for the control plane

**Status:** Accepted
**Date:** 2026-11-02
**Deciders:** Aagaman K.C.

## Context

CloudForge's control plane serves three audiences from one process:
- a REST API for programmatic deploys
- a web UI for developers to self-serve
- a webhook receiver for GitHub PR events

The workload it manages is Kubernetes — so the control plane must be able to
read Prometheus metrics, run an in-process reconciler loop, and talk to
Postgres. The team is one person for six days.

## Decision

Use **FastAPI** (Python 3.12), **Jinja2 + HTMX** for the UI, **SQLAlchemy**
with Postgres for persistence, and an **in-process asyncio reconciler**
(no separate worker process).

## Consequences

**Positive**
- FastAPI generates OpenAPI docs automatically at `/docs`. That page is a
  live API demo a hiring manager can click through in an interview.
- Pydantic schemas give us request/response validation for free, which
  matters for a platform that mutates cluster state on every request.
- Python has first-class Kubernetes, Prometheus, and Git clients. No
  language battle.
- One language for API, tests, scripts, and the reconciler loop. No
  polyglot tax for a solo developer on a six-day clock.
- Jinja + HTMX keeps the UI as three server-rendered templates. It saves
  ~5 hours and ~400 MB of node_modules versus Next.js. The UI is a view of
  the platform, not the point of the project.

**Negative**
- Async Python (asyncio + FastAPI) has a shallower debugging toolkit than
  Go or Rust when things go wrong at 23:00. Accept.
- The in-process reconciler cannot scale horizontally — two API replicas
  would run two reconcilers and double the SLO samples. We accept this
  for the demo. In production the reconciler would move to a separate
  deployment with a lease in Postgres (documented in ADR-0005).
- Jinja + HTMX is not a general-purpose SPA framework. If the UI needs
  complex client-side state later, we'd migrate to a real frontend. Not
  in scope for v1.

## Alternatives considered

| Option | Why rejected |
|---|---|
| **Next.js + FastAPI** | Splits the codebase in two, adds a Node toolchain, and duplicates types. The UI is a view; it should not be a second project. |
| **Go + chi** | Great for the API, but the ecosystem for Kubernetes helpers, Helm rendering, and Jinja-style templating is thinner. Would add ~4 hours of glue code on a 6-day clock. |
| **Django** | Batteries-included, but its opinionated ORM + admin + auth stack fights FastAPI's lightweight async model. Wrong tool for an API-first service. |
| **Flask** | Simpler than FastAPI, but no native Pydantic validation, no auto OpenAPI, no async. Every feature would be a plugin. |

## Related

- ADR-0002 (in-process reconciler vs Redis + ARQ) — downstream decision
- ADR-0003 (EKS + IRSA) — the platform's runtime on Day 6
- `docs/plan.md` §5 (F1, F3)