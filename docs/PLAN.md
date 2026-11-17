# CloudForge — Build Plan (v0.3)

> Self-service deployment & reliability platform.

> Target: a portfolio project a hiring manager reads for 3 minutes and believes.

**Status:** decided. This revision replaces v0.2.

**What changed and why:** v0.2 assumed an AWS Academy Cloud Foundations sandbox
(no EKS, no ECR, no IAM writes, wiped every session). The environment is now a
personal AWS account with **$100 of credit** and access to IAM, EKS, and ECR.
This upgrades the AWS chapter from "documented-only" to "actually built." The
local-first strategy, GitOps deployment path, SLO release gate, and core
architecture remain unchanged; the AWS chapter and schedule are expanded.

---

## 0. TL;DR of the decisions

| # | Decision | Why |
|---|----------|-----|
| 1 | **kind is the daily driver; AWS is used for focused demos** | Local development is fast, repeatable, and costs nothing in AWS |
| 2 | **k3s is the daily-driver cloud cluster; EKS is a one-day chapter** | k3s demonstrates cluster bootstrap; EKS demonstrates managed Kubernetes, IRSA, OIDC, ECR, and ALB integration |
| 3 | **GitOps is the deploy mechanism**; the API never applies workloads | The control plane commits desired state; ArgoCD converges the workload plane |
| 4 | **AWS infrastructure is disposable by design** | Compute is created for demos and destroyed after each session; state and registry assets persist |
| 5 | **IAM writes are available** | Implement OIDC, IRSA, per-service-account roles, ECR access, and ALB controller permissions |
| 6 | **Jinja + HTMX, not Next.js** | The objective is Docker, Kubernetes, Actions, AWS, and Terraform; the UI is a view |
| 7 | **In-process reconciler, not Redis + ARQ** | One fewer service to debug; the separation of concerns remains |
| 8 | **The error-budget release gate is untouchable** | It is a distinctive SRE and release-engineering artifact |
| 9 | **Taskfile, not Makefile** | Use the Windows-native `task` binary and avoid requiring WSL |
| 10 | **Six working days plus D0 setup** | D1–D5 deliver the core platform and k3s; D6 is reserved for EKS |
| 11 | **AWS target spend: $5–10; alert threshold: $20** | $100 credit gives room for planned demos, but Budgets notify rather than enforce a hard cap |

---

## 1. What we are actually optimizing for

A recruiter spends \30 seconds. A hiring manager spends \3 minutes. An engineer

who might interview you spends \15 minutes. Total budget: **37 hours**. Every

artifact has to pay for itself.

| Reader | Artifact that wins | Effort | Priority |
|--------|--------------------|--------|----------|
| Recruiter | README hero: one diagram, one GIF, one sentence | 2h | P0 |
| Hiring manager | "What this demonstrates" table + `task up` that works | 5h | P0 |
| Engineer | ADRs, runbooks, SLO math, honest tradeoffs | spread out | P0 |
| Interviewer | 5-minute live demo you can repeat from memory | 4h | P1 |

The project is **not** the deliverable. The repository, the documentation and the

demo are the deliverable. A perfect cluster nobody can reproduce is worth zero.

Non-negotiables, so we don't drift:

- `git clone && task up` works on a machine with only Docker installed.

- Every day leaves `main` green and demoable.

- No secrets in git. One leaked key in the history is fatal to the story.

- Every deliberate scope exclusion has a written production design or an explicit deferral note.

- Nothing is deleted from scope; anything that slips goes to the deferral list in §8.

---

## 2. Changes from v0.2 (and why)

| v0.2 | v0.3 | Rationale |
|------|------|-----------|
| Cloud Foundations sandbox, wiped per session | **Personal AWS account, $100 credit, persistent** | Enables real remote state, EKS, ECR, IAM, and billing visibility |
| k3s on 3 EC2 instances as the only AWS story | **k3s daily-driver chapter plus one-day EKS chapter** | Demonstrates self-managed cluster bootstrap and managed Kubernetes |
| GHCR only; no AWS identity federation | **GHCR primary plus ECR for EKS; GitHub Actions OIDC** | Demonstrates private registry access without long-lived AWS keys |
| Local disposable Terraform state | **S3 remote state with DynamoDB state locking** | Persistent account resources allow durable, shared state |
| Next.js, 4 screens | **Jinja + HTMX, 3 screens** | Keeps the UI lightweight and focused on infrastructure engineering |
| Redis + ARQ worker | **In-process reconciler** | One fewer service; same separation of concerns |
| Alembic migrations | **`create_all` at startup** | Five tables and a focused portfolio timeline |
| Loki | **Cut** | High memory cost for low marginal credibility in this project |
| Chaos Mesh | **Scripted pod-kill and latency injection** | Demonstrates the reliability concepts without a large CRD setup |
| Cluster Autoscaler, IRSA, ALB controller | **IRSA + OIDC + AWS Load Balancer Controller implemented; autoscaling documented** | IAM writes are available, but the schedule remains bounded |
| k3s join-token and TLS SAN runbook only | **k3s runbook plus EKS/IRSA/ALB implementation evidence** | Shows both self-managed and managed Kubernetes operations |
| Modelled pricing only | **AWS Budgets + Cost Explorer + estimated per-environment costs** | Actual account spend can be reviewed; application projections remain estimates |
| No EKS, ECR, or IAM writes | **EKS + ECR + IAM write access** | Managed Kubernetes and workload identity can be demonstrated directly |
| `iam-design.md` only | **`iam-design.md` + `iam-implementation.md`** | Document the design and include evidence from the working implementation |

---

## 3. Hard constraints and AWS operating rules

### AWS personal account ($100 credit)

| Constraint | Value | Consequence |
|------------|-------|-------------|
| Region | **us-east-1** | Pin the AWS provider and all regional resources; do not drift regions |
| Credit | **$100 credit** | Project target spend is approximately **$5–10**; configure a **$20 Budget alert** before creating resources |
| Account lifetime | Persistent | Nothing is wiped automatically; compute resources must be destroyed deliberately after each session |
| IAM | Write access available | Build OIDC, IRSA, per-service-account roles, and permissions required by EKS integrations |
| EC2 | Use `t3.medium` unless verified otherwise | Verify quotas and current prices before applying |
| EKS | Available | Build once during the dedicated EKS chapter; destroy it after recording |
| ECR | Available | Keep GHCR as the normal CI registry; use ECR in the EKS chapter to demonstrate private image pulls |
| VPC | Full control | Use a dedicated VPC module shared by k3s and EKS Terraform configurations |
| Route 53 / ACM | Available | Use `sslip.io` for demos unless a real domain and certificate are deliberately configured |
| Cost visibility | AWS Budgets and Cost Explorer available | Review actual spend after each session and retain evidence |

**Available and in scope:** EC2, VPC, EKS, ECR, IAM, OIDC, S3, DynamoDB for Terraform state locking, CloudWatch, AWS Budgets, Cost Explorer, and AWS Load Balancer Controller / ALB integration.

**Available but out of scope:** ECS, API Gateway, CodeBuild, CodePipeline, EventBridge, and SQS. The platform does not need these services; adding them would dilute the two-plane architecture.

### The cost plan

The $100 credit is a ceiling, not a target. Aim to spend **$5–10 total** and configure a **$20 AWS Budget alert** before any Terraform apply.

A Budget alert is a notification mechanism, **not a hard spending cap**. It may arrive after usage has occurred. Cost control therefore depends on short demo windows, checking Cost Explorer, and destroying billable resources.

| Workload | Planned usage | Planning estimate |
|---|---:|---:|
| k3s demo: 3 × `t3.medium` | 5 demo days × 5 hours | ~$2.50 |
| EKS chapter: control plane, 3 nodes, and ALB | One dedicated 4-hour session | ~$1–2 planning allowance; verify current pricing |
| ECR image storage | ~2 GB | ~$0.20/month estimate |
| S3 Terraform state | Persistent, small state files | Negligible; estimate ~$0.05 |
| DynamoDB state-lock table | Low-volume locking | Expected to be low-cost; verify current account pricing |
| NAT Gateway | **Avoid for this project** | $0 planned; use public subnets with tightly scoped security groups for the short-lived demo |

These are rough planning figures, not a billing guarantee. Actual charges depend on region, instance uptime, EKS control-plane pricing, load balancer hours, data transfer, EBS volumes, public IPv4 addresses, and current AWS rates. Check the AWS Pricing Calculator and Cost Explorer before and after each demo.

### Two-cluster strategy (plus local kind)

| Environment | When | Cost strategy | Purpose |
|---|---|---|---|
| `kind` | Daily development and CI | $0 AWS spend | Fast local development, tests, and end-to-end validation |
| k3s on 3 × `t3.medium` | Selected demo sessions | Approx. $0.10/hour for the planned compute configuration; verify actual bill | Demonstrate Terraform + cloud-init + self-managed Kubernetes |
| EKS | One dedicated chapter only | Short, planned session; destroy after recording | Demonstrate managed Kubernetes, OIDC, IRSA, ECR, and ALB Ingress |

Why keep k3s? It demonstrates that you understand the nodes, bootstrap process, join token, networking, and cluster operations—not just the managed service wizard. Why add EKS? It demonstrates managed-Kubernetes patterns expected in cloud engineering roles. The same Helm charts and application should run on `kind`, k3s, and EKS wherever practical.

### Persistent versus disposable AWS resources

Bootstrap the remote backend deliberately: create the S3 state bucket and DynamoDB lock table in a small one-time bootstrap configuration using local state, then migrate the main Terraform state to the S3 backend. Do not configure a backend that depends on resources Terraform has not created yet.

Keep only the resources needed to preserve work:

- **Keep:** the S3 Terraform state bucket, DynamoDB lock table, and ECR repositories/images (subject to storage cost).
- **Destroy after each AWS session:** EC2 instances, EKS cluster and node groups, load balancers, NAT resources if any, temporary volumes, and other demo infrastructure.
- **Before destroying:** inspect `terraform plan -destroy`, confirm the workspace/account/region, and verify that persistent state and registry resources are excluded.
- **Never rely on the $100 credit as a substitute for cleanup.**

`task aws:down` must show a destroy plan and require explicit `--yes` confirmation. It must refuse to destroy the state bucket, lock table, or persistent ECR repositories unless a separate deliberate retention/deletion workflow is used.

### What IAM write access unlocks

| Production pattern | v0.2 sandbox | v0.3 personal account |
|---|---|---|
| Managed Kubernetes (EKS) | Documented only | **Built in the dedicated EKS chapter** |
| Per-pod identity (IRSA) | Documented only | **Built and verified from a pod** |
| GitHub Actions → AWS via OIDC | Documented only | **Built; no long-lived AWS keys in GitHub secrets** |
| ECR private image pull | Unavailable | **Built and demonstrated** |
| AWS Load Balancer Controller / ALB | Documented only | **Built and demonstrated** |
| Cluster Autoscaler / Karpenter | Documented only | **Still documented / stretch goal** |
| Cost Explorer + Budgets | Modelled only | **Real budget alert and actual cost review** |

Both `docs/security/iam-design.md` and `docs/security/iam-implementation.md` ship. The design document explains trust relationships and least privilege; the implementation document records Terraform output and proof that a workload assumed its intended role.

### Day-0 AWS safety setup

1. Sign in and verify the AWS account ID and selected profile.
2. Pin `us-east-1`.
3. Create a $20 AWS Budget with notifications at 50%, 80%, and 100%.
4. Open Cost Explorer and confirm billing visibility.
5. Record the account ID, region, budget name/ID, and verification timestamp in `docs/aws-verification.md`. Do not commit credentials, access keys, session tokens, or other secrets.
6. Run a read-only capability and quota check before Terraform. Save the output in `docs/aws-verification.md`.

---

## 4. Architecture

Two planes. That distinction is the whole point of the project.

```mermaid

flowchart TB

  subgraph CP["Control plane - namespace cloudforge-system"]

    API["api - FastAPI<br/>REST, webhooks, UI, audit"]

    RC["reconciler loop<br/>TTL, drift, SLO sampling"]

    PG[("postgres<br/>apps, envs, deploys, events")]

    API --> PG

    RC --> PG

  end

  subgraph DS["Desired state"]

    GIT[("GitHub repo<br/>gitops/envs/**")]

  end

  subgraph ARGO["ArgoCD"]

    AD["app-of-apps<br/>sync, self-heal"]

  end

  subgraph WP["Workload plane"]

    NS1["cf-demo-prod<br/>quota, limits, netpol"]

    NS2["cf-demo-pr-42<br/>TTL 72h"]

    NS3["cf-cloudforge-prod"]

  end

  subgraph OBS["Observability"]

    PROM["Prometheus"]

    GRAF["Grafana"]

    AM["Alertmanager"]

  end

  API -- "commit desired state" --> GIT

  GIT --> AD

  AD -- "sync" --> NS1

  AD -- "sync" --> NS2

  AD -- "sync" --> NS3

  NS1 -- "ServiceMonitor" --> PROM

  PROM --> GRAF

  PROM -- "burn rate" --> RC

  RC -- "409 budget exhausted" --> API

```

The rule that makes this a platform and not a script: the control plane never mutates the workload plane directly. It writes desired state to git; ArgoCD converges. Every deploy is reviewable, revertable and auditable by construction.

Dogfooding: CloudForge is deployed by CloudForge, as cf-cloudforge-prod. Good demo line, and a real integration test.

### AWS topology — two clusters, one shared platform

**k3s cluster (D5, demo sessions; estimated ~$0.10/hour for the planned compute):**

```mermaid
flowchart LR
  TF["terraform apply"] --> VPC["VPC + subnets"]
  TF --> SG["security groups"]
  TF --> S1["k3s server<br/>t3.medium"]
  TF --> S2["k3s agents<br/>2 x t3.medium"]
  TF --> S3[("S3 Terraform state")]
  TF --> DD[("DynamoDB state lock")]
  TF --> CW["CloudWatch logs"]
  S1 --> K["k3s cluster"]
  S2 --> K
  K --> P["CloudForge + ArgoCD + app"]
  IP["EC2 instance profile<br/>(node-level permissions only)"] -.-> S1
  IP -.-> S2
```

**EKS cluster (D6 only; create, validate, record, and destroy in one dedicated session):**

```mermaid
flowchart LR
  TF["terraform apply"] --> VPC["VPC + subnets"]
  TF --> EKS["EKS control plane"]
  TF --> NG["managed node group<br/>3 x t3.medium"]
  TF --> ECR["ECR repository"]
  TF --> NODEIAM["Node IAM role<br/>ECR image pull"]
  NODEIAM --> NG
  TF --> OIDC["OIDC provider"]
  OIDC --> IRSA["IRSA roles<br/>per service account"]
  IRSA --> EBS["EBS CSI driver"]
  IRSA --> ALB["AWS Load Balancer Controller"]
  EKS --> NG
  NG --> K["Kubernetes"]
  K --> ARGO["Argo CD"]
  ARGO --> APP["CloudForge"]
  APP --> ALB
```

The same Helm charts and application should run on `kind`, k3s, and EKS. The ingress and storage integrations may differ by cluster. The EKS chapter proves the managed-Kubernetes identity and ingress patterns; it is not intended to become the daily development environment.

Control-plane data model

```text

apps(id, name, repo_url, default_branch, port, health_path,

     slo_target_pct, monthly_budget_usd, owner, created_at)

environments(id, app_id, name, kind[prod|staging|preview], namespace,

     host, ttl_expires_at, status, created_at)

deployments(id, env_id, git_sha, image, status[pending|progressing|healthy|

     failed|rolled_back|blocked], started_at, finished_at, actor, reason)

events(id, deployment_id, ts, type, message, payload_json, actor)

slo_samples(id, env_id, ts, availability, latency_p95_ms, budget_remaining_pct)

```

Every mutation writes an events row. The audit trail is not a feature added at the end; it is a column written by every code path from Day 1.

Deploy sequence

```mermaid

sequenceDiagram

  participant U as User or PR

  participant A as api

  participant G as gitops repo

  participant R as ArgoCD

  participant K as cluster

  U->>A: POST /apps/{id}/deployments

  A->>A: gate: security, budget, error budget

  alt gate refuses

    A-->>U: 409 + written reason, audited

  else gate passes

    A->>G: commit Application + values.yaml

    A-->>U: 202 + deployment_id

    G->>R: poll

    R->>K: sync

    A->>K: watch rollout

    A->>A: healthy, failed, or rolled_back

  end

```

Rollback is git revert of the generated commit. The platform records the revert, ArgoCD converges, and the deployment row carries rolled_back plus the actor who triggered it.

## 5. Feature specifications

Each feature states the problem, the design, the demo, and what it proves. A feature that cannot answer all four is cut. Depth is budgeted, not aspirational.

| ID | Feature | Depth | Day |
| --- | --- | --- | --- |
| F1 | Self-service deploy with GitOps delivery | core | 2-3 |
| F2 | Preview environment per pull request | deep | 4 |
| F3 | SLO, error budget, release gate | deep | 4 |
| F4 | Security gate: scan, SBOM, admission control | deep | 4 |
| F5 | Chaos lab | thin | 4 |
| F6 | Cost guardrails | thin | 4 |

F1 — Self-service deployment with GitOps delivery

Problem. Developers hand-edit YAML and kubectl apply from laptops. Design. App registration provisions a namespace with ResourceQuota, LimitRange, default-deny NetworkPolicy and a ServiceAccount. The platform renders the shared app-template Helm chart to gitops/envs/<app>/<env>/, commits it with the deployment ID and actor in the message, and ArgoCD (auto-sync, self-heal, prune off) converges the cluster. The API watches the rollout and records pending → progressing → healthy | failed. Demo. Register an app in the UI, watch the namespace appear, the ArgoCD card turn green, the URL go live. Proves. Multi-tenancy, Helm templating, quota and RBAC, GitOps, rollout semantics, drift detection.

F2 — Preview environment per pull request

Problem. Reviewers test on shared staging. Design. HMAC-verified GitHub webhook on pull_request for opened, synchronize and closed. Creates cf-<app>-pr-<n> with a 72-hour TTL and the host pr-<n>.preview.localhost, commits it to gitops, comments the URL on the PR, and deletes the namespace and Application on close or merge. The reconciler sweeps stale environments every 10 minutes. Duplicate webhook deliveries must be idempotent — that is the hard part. Demo. Open a PR, get a live environment and a bot comment; close it, watch it vanish. Proves. Webhooks, lifecycle automation, DNS naming, namespace-per-tenant, idempotency.

F3 — Reliability engine: SLOs, error budgets, release gates

Problem. "Is it safe to ship?" is answered by vibes. Design.

SLIs from Prometheus: availability = 1 - rate(5xx)/rate(total), and latency = histogram_quantile(0.95, ...).

SLO: 99.5% availability and 300 ms p95 over a configurable window. The demo uses a 15-minute window so a classroom cluster produces meaningful numbers; 7 days is the documented production value. Say this out loud in the video.

Burn-rate alerts using the multi-window pattern (1h with 5m at 14.4x, 6h with 30m at 6x).

The reconciler samples budgets every minute into slo_samples.

Release gate: promotion returns 409 when the budget remaining is under 10% or the burn rate is over 2x, unless force=true with a written reason that lands in events. Demo. k6 load with an induced 500-error flag. The burn alert fires, the burn-down dashboard goes vertical, and the next deploy is refused by the platform. Roll back; the budget recovers. Proves. SLI/SLO/error-budget literacy, PromQL, alert design, release engineering, and the discipline to block your own deploy.

F4 — Security gatekeeper

Problem. Unsigned, unscanned, privileged images reach production. Design.

CI: trivy fs (dependencies, secrets, misconfiguration), trivy image failing on CRITICAL, syft SPDX SBOM as a build artifact, push to GHCR. cosign keyless signing is a stretch goal.

Cluster: Kyverno policies — no :latest, resource limits required, non-root, no privileged or hostPath.

Policy tests with conftest or kyverno test, asserting both the allow and the deny case. A policy without a negative test does not count.

Terraform: checkov and tflint in CI. Demo. Push a deliberately bad manifest and show the admission denial; show a CRITICAL CVE failing the build; show the SBOM artifact. Proves. DevSecOps, supply chain, admission control as code, and treating policy like software.

F5 — Chaos lab (thin but real)

Design. Scripted experiments in chaos/, versioned, each with its hypothesis written at the top: pod deletion against a PDB, and 400 ms of injected latency. Run under a k6 ramp so there is real traffic to disturb. Demo. Kill 50% of pods under load — availability holds because of PDBs and readiness gates, and the dip is visible on the graph. Then inject latency until p95 breaches the SLO and the burn alert fires. Proves. Hypothesis-driven chaos, blast-radius control, and that an experiment connects to an SLO rather than to a screenshot.

F6 — Cost guardrails (thin but real)

Design.

TTL reaper: cloudforge.io/ttl-hours annotation, reconciler deletes and logs.

Estimated per-environment cost: `config/pricing.yaml` (vCPU-hour, GB-hour, ELB-hour) multiplied by requested resources and uptime, shown per environment in USD per month. Separately, use AWS Budgets and Cost Explorer to review actual account-level spend.

Idle detection: no requests in the window, so the environment is flagged and the UI suggests cleanup.

Budget: monthly_budget_usd per app; projected spend over budget blocks new environments with the same 409 mechanism as F3. Demo. Create three preview environments, show projected spend, show one go idle, watch the TTL deletion. Proves. FinOps thinking and lifecycle economics. Be explicit that per-environment allocation is an estimate, while AWS Budgets and Cost Explorer provide actual account-level billing data.

## 6. Repository layout

```text
cloudforge/
├── backend/
│   ├── app/
│   │   ├── main.py
│   │   ├── api/                 # apps, environments, deployments, alerts, webhooks, UI
│   │   ├── core/                # config, DB, logging, metrics, security
│   │   ├── models/              # SQLAlchemy tables + Pydantic schemas
│   │   ├── services/            # Kubernetes, renderer, GitOps, SLO, gate, cost
│   │   ├── worker/              # in-process reconciler
│   │   └── templates/           # Jinja + HTMX UI
│   ├── tests/                   # unit + kind-based e2e
│   ├── Dockerfile
│   └── pyproject.toml
├── sample-app/                  # demo tenant: /metrics, /slow, /fail
├── platform/
│   └── charts/
│       ├── app-template/        # shared chart for tenant applications
│       └── cloudforge/          # CloudForge platform chart
├── gitops/
│   ├── argocd/                  # app-of-apps, projects, RBAC
│   └── envs/                    # generated desired state, committed by platform
├── infra/terraform/
│   ├── modules/
│   │   ├── networking/          # VPC, subnets, routes, security groups
│   │   ├── compute/             # EC2, cloud-init, k3s bootstrap
│   │   ├── eks/                 # EKS, node group, OIDC, IRSA
│   │   ├── registry/             # ECR repositories and lifecycle policy
│   │   ├── storage/              # S3 state bucket + DynamoDB lock table
│   │   └── observability/        # CloudWatch log group
│   └── envs/
│       ├── k3s-demo/
│       └── eks-demo/
├── scripts/
│   ├── cloud-init/               # k3s server and agent bootstrap
│   ├── aws-probe.sh              # read-only account, permission, and quota checks
│   └── preflight.ps1             # local CLI installation/version checks
├── policies/                     # Kyverno policies + negative tests
├── observability/
│   ├── prometheus/               # SLI, burn-rate, and alert rules
│   └── grafana/                  # dashboards as JSON
├── chaos/                        # experiments with written hypotheses
├── loadtest/                     # k6 scenarios
├── kind/cluster.yaml
├── docs/
│   ├── plan.md
│   ├── architecture.md
│   ├── adr/                      # ADR-0001 through ADR-0005
│   ├── runbooks/
│   ├── postmortems/
│   ├── security/
│   │   ├── iam-design.md
│   │   └── iam-implementation.md
│   ├── aws-verification.md
│   ├── cost-model.md
│   ├── demo-script.md
│   └── img/
├── .github/workflows/            # ci.yml, build.yml, e2e.yml
├── Taskfile.yml
└── README.md
```

## 7. Toolchain and Windows workflow

Keep the repository outside OneDrive-synced folders. The current shell was at `C:\projects\CloudForge`; the updated D0 instruction is to use a stable local path such as `C:\dev\cloudforge` and verify the move before proceeding. This avoids sync conflicts in `.venv`, `node_modules`, Docker build contexts, and `.git`.

Verified on this machine

| Tool | Version | Note |
| --- | --- | --- |
| Docker Desktop | installed; daemon was not running at last check | Start it; configure 6 GB RAM and 4 CPUs; verify with `docker info` |
| kind | v0.33.0-alpha | Pin a stable release in preflight |
| kubectl | v1.34.1 | fine |
| Terraform | v1.15.9 | fine |
| Helm | v4.2.2 | Pin 3.16 if a chart misbehaves |
| Python | 3.12.0 | via py -3.12 if the Store stub wins |
| Node | v22.23.0 | not needed for the build |
| git | 2.54.0 | fine |
| GitHub CLI (`gh`) | v2.104.0 installed | Restart PowerShell so the updated PATH is loaded; verify `gh --version` |

Missing, installed by scripts/preflight.ps1 and version-asserted: task, trivy, syft, k6, tflint, checkov, conftest, gitleaks, argo.

Taskfile entrypoints

```text
task up          # kind + ingress + platform + Argo CD + Prometheus (idempotent)
task down        # destroy the local kind cluster
task dev         # API with hot reload, against the local cluster
task test        # unit tests, lint, and policy tests
task e2e         # kind-based end-to-end tests
task demo        # seed data, open the browser, print the demo script
task aws:up      # provision selected AWS demo infrastructure after safety checks
task aws:down    # show destroy plan; require --yes; preserve S3 state, lock table, and ECR
```

## 8. Milestones

Six working-day checkpoints plus D0 setup. Each checkpoint ends with something reproducible or demonstrable.

### Day 0 — setup checkpoint (2–3 hours)

1. Move the repository to `C:\dev\cloudforge` (or another non-OneDrive path) and confirm `git status` is clean.
2. Start Docker Desktop. Configure 6 GB RAM and 4 CPUs. Verify with `docker info --format "{{.MemTotal}} MB RAM / {{.NCPU}} CPUs"`; target approximately 6400 MB / 4 CPUs.
3. Restart PowerShell and verify `gh --version` (the CLI is installed, but the current shell may not have refreshed PATH).
4. Pre-pull `python:3.12-slim`, `postgres:16-alpine`, `kindest/node:v1.31.0`, `prom/prometheus`, and `grafana/grafana`.
5. Install and version-check the missing CLIs with `scripts/preflight.ps1`: `task`, `trivy`, `syft`, `k6`, `tflint`, `checkov`, `conftest`, `gitleaks`, and `argocd`.
6. Configure the $20 AWS Budget alert before any billable AWS resources are created. Verify account ID and `us-east-1`; do not run Terraform yet.
7. Create/verify the public GitHub repository and push the plan update.

Docker version was reported as 29.5.3 and Python as 3.12.0. Docker daemon was not running at the last check. GitHub CLI v2.104.0 was installed, but PowerShell needed to be restarted to refresh PATH. The user is already comfortable with Docker, so skip basic Docker warm-up and move directly to the FastAPI foundation once the two environment checks pass.

| # | Day | Focus | Exit criteria |
|---|---|---|---|
| D1 | Day 1 | FastAPI + Docker + Postgres + tests + CI | `docker compose up` serves `/health`; 15 tests pass; GitHub Actions is green; database volume survives restart |
| D2 | Day 2 | Kubernetes + Helm | `task up` completes in under 8 minutes; register and deploy an app on kind; app is reachable |
| D3 | Day 3 | Argo CD + observability | A Git commit is the deployment source of truth; Grafana shows RPS, p95, and error ratio per environment |
| D4 | Day 4 | Reliability, CI security, previews | Release is refused with HTTP 409 when the error budget is exhausted; PR creates and deletes preview environment; Trivy blocks a CRITICAL CVE |
| D5 | Day 5 | Terraform + AWS k3s + portfolio | `terraform apply` provisions a 3-node k3s cluster; CloudForge runs on it; README/demo assets are ready; `v1.0.0` is tagged |
| D6 | Day 6 | EKS + OIDC + IRSA + ALB + demo | EKS works end-to-end with IRSA, OIDC, ECR image pull, and ALB Ingress; record the 5-minute demo; `task aws:down` destroys billable infrastructure |

Definition of done for every day: tests added, main green, one screenshot in docs/img/, and five lines in docs/log.md recording what broke and how you found it. That log becomes the postmortem and the interview material.

Deferral order — nothing is deleted from scope; items slip in this order if the schedule overruns. Cut top-down:

1. Working `task up`, dashboard, and deploy flow
2. README, architecture diagrams, and demo video
3. SLO engine and release gate
4. Actions build, scan, and SBOM
5. Preview environments
6. Grafana dashboards
7. Terraform + k3s on AWS
8. EKS chapter (D6) — first AWS feature to defer if behind
9. Chaos experiments
10. Kyverno policies
11. Cost guardrails

Never sacrifice a reproducible local quickstart, a truthful README, or a recorded demo. If D5 slips, record the local/k3s demo first; do not rush the EKS chapter at the expense of cleanup and evidence.

## 9. Quality gates

ruff and mypy clean on backend/.

Coverage at or above 70% on backend/app/services, not on glue.

helm lint and kubeconform on every rendered manifest.

Policy tests must fail when a policy is deleted — a mutation check, not a formality.

No :latest tags, no plaintext secrets, no hostPath, no privileged pods.

Terraform: fmt, validate, tflint, checkov in CI.

gitleaks in CI, and once more before the repository goes public.

## 10. Risk register

| Risk | Likelihood | Impact | Mitigation |
| --- | --- | --- | --- |
| OneDrive corrupts the repository | high | fatal | Relocate to C:\dev\cloudforge before Day 1 |
| Six-day scope overruns | high | high | Pre-decided deferral order in §8; cut features, never the local demo or cleanup |
| ArgoCD git-commit path is fiddly | medium | medium | Fall back to helm upgrade --install; keep gitops as rendered state and demonstrate sync manually |
| k3s agents never join | medium | medium | Retry loop in cloud-init before the join; verify with kubectl get nodes before anything else |
| AWS resources are accidentally left running | medium | high | $20 Budget notifications, per-session cleanup checklist, Cost Explorer review, and `task aws:down` |
| Account quota or IAM policy blocks a resource | medium | medium | Verify quotas and permissions before apply; capture the error and document a least-privilege workaround |
| EKS chapter overruns | medium | medium | Defer EKS before sacrificing the local demo, README, or cleanup; keep the design and partial evidence documented |
| Helm 4 breaks a chart | medium | low | Pin Helm 3.16 in preflight |
| Terraform state or lock table is deleted | low | fatal | Keep S3 state and DynamoDB lock resources separate from demo destroy targets; enable S3 versioning |
| Ports 80 and 443 already in use | medium | low | netstat before task up; remap the kind host ports |
| *.localhost does not resolve in curl | high | low | curl --resolve in every script, from Day 2 |

## 11. Portfolio artifacts checklist

- `README.md`: hero architecture diagram, 60-second GIF, "what this demonstrates" table, and one-command local quickstart.
- 5 ADRs with real tradeoffs, including the two-cluster strategy and GitOps boundary.
- Update ADR-0003 to record the actual EKS workload-identity / IRSA implementation.
- Update ADR-0004 to record GitHub Actions OIDC federation and the ECR publishing/pull path.
- Update ADR-0005 for the persistent S3 backend and DynamoDB state-locking decision.
- 4 operational runbooks, including k3s node replacement/join, EKS access, rollback, and AWS cleanup.
- 1 real postmortem with timeline, impact, root cause, and action items.
- `docs/security/iam-design.md`: IRSA + OIDC design, trust-policy JSON, and least-privilege explanation.
- `docs/security/iam-implementation.md`: Terraform output and screenshot/evidence of a pod assuming its intended role (`aws sts get-caller-identity` from inside the pod).
- `docs/aws-verification.md`: verified account ID, region, budget name/ID, quota checks, and non-secret verification evidence.
- `docs/cost-model.md`: planning estimates, actual Cost Explorer observations, and explicit notes about what is estimated versus billed.
- 5-minute demo video and `docs/demo-script.md`.
- Green CI badge including the kind-based end-to-end job.
- Release `v1.0.0`, repository topics, and social preview image.

### The three interview stories this buys you

1. "I built a self-service platform where the API never touches the cluster — it commits desired state and Argo CD converges." Demonstrates platform engineering, GitOps, and reconciliation.
2. "A deploy was blocked by my own error-budget gate, and I wrote the postmortem explaining why that was correct." Demonstrates SRE judgment rather than tool memorisation.
3. "I built and ran the same platform on kind, k3s, and EKS. The EKS chapter uses OIDC + IRSA, ECR, and ALB Ingress, and I can show the Terraform apply and destroy evidence plus the actual cost review." Demonstrates portability, managed Kubernetes, workload identity, and FinOps discipline.

## 12. Decisions and open items

- **AWS Budget:** create a $20 alert on D0, with notifications at 50%, 80%, and 100%. Remember: this is an alert, not an automatic spending cap.
- **Region:** `us-east-1`, pinned in the AWS provider and all regional data sources.
- **Domain:** not required. Use `sslip.io` on AWS and `*.localhost` locally. A personal domain can be added later if it materially improves the demo.
- **EKS timing:** D6 is the dedicated EKS chapter. If D5 overruns, defer EKS to D7 rather than rushing the demo or leaving resources running.
- **ShipGate alternative:** not started; remains a fallback only.
- **Terraform state:** S3 backend plus DynamoDB locking; keep both outside the disposable demo stack. Enable S3 versioning and never commit state files.

## 13. Immediate next step

### D0 completion checks

- [ ] Repository is outside OneDrive sync, preferably at `C:\dev\cloudforge`.
- [ ] Docker Desktop is running and reports approximately 6 GB RAM / 4 CPUs.
- [ ] A newly opened PowerShell session reports `gh --version`.
- [ ] Required base images are pulled.
- [ ] `scripts/preflight.ps1` installs and verifies the required CLIs.
- [ ] AWS account ID and `us-east-1` are verified.
- [ ] $20 AWS Budget notifications are configured.
- [ ] No billable AWS infrastructure has been created yet.

### D1 / Lesson 1 — FastAPI foundation

Build the foundation: FastAPI with `/health`, `/readyz`, and `/metrics`; PostgreSQL behind a configuration flag; a multi-stage non-root Dockerfile; pytest; GitHub Actions CI skeleton; `scripts/preflight.ps1`; and ADR-0001.

Nothing EKS, no Terraform apply, and no billable AWS infrastructure in this lesson. The learner writes the code and runs the commands; each component is explained before moving on.

Target `/health` response:

```json
{
  "status": "healthy",
  "service": "cloudforge",
  "version": "1.0.0"
}
```
