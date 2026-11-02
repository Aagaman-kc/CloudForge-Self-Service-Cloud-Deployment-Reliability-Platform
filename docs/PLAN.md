# CloudForge — Build Plan (v0.2)

> Self-service deployment & reliability platform.
> Target: a portfolio project a hiring manager reads for 3 minutes and believes.

**Status:** decided. This revision replaces v0.1.
**What changed and why:** v0.1 assumed an AWS Academy Learner Lab with EKS and a
7-week runway. The real environment is an AWS Academy Cloud Foundations sandbox
that is wiped every session and does not offer EKS or ECR. The deadline is
Nov 7. Both facts change the AWS chapter, the UI choice, and the schedule —
nothing else.

---

## 0. TL;DR of the decisions

| # | Decision | Why |
|---|----------|-----|
| 1 | **kind is the daily driver**, AWS is a one-day sprint | The account is wiped at session end; local is the only place work can accumulate |
| 2 | **EKS is replaced by k3s on 3 x t3.medium** | EKS and ECR are not on the sandbox allowlist. Not a choice — a constraint |
| 3 | **GitOps is the deploy mechanism**; the API never applies workloads | The single strongest "I understand platform engineering" signal in the repo |
| 4 | **Infrastructure is disposable by design** | The sandbox enforces immutable infrastructure; `terraform apply` is how each session starts |
| 5 | **Zero IAM writes**; `LabRole` via `LabInstanceProfile`, plus an `iam-design.md` for the IRSA design we cannot build | Turns the constraint into evidence of production knowledge |
| 6 | **Jinja + HTMX, not Next.js** | The objective is Docker, Kubernetes, Actions, AWS and Terraform. A React app is not on that list |
| 7 | **In-process reconciler, not Redis + ARQ** | One fewer service to debug at 23:00, in a 37-hour week |
| 8 | **The error-budget release gate is untouchable** | It is the only artifact here most candidates cannot produce |
| 9 | **Taskfile, not Makefile** | No `make` and no WSL on this machine; `task` is one Windows-native binary |
| 10 | **5 days, 6 checkpoints** | Nov 3 to Nov 7 at roughly 9 hours a day |

---

## 1. What we are actually optimizing for

A recruiter spends ~30 seconds. A hiring manager spends ~3 minutes. An engineer
who might interview you spends ~15 minutes. Total budget: **37 hours**. Every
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
- Every "we can't do X in the sandbox" has a written production design for X.
- Nothing is deleted from scope; anything that slips goes to the deferral list in §8.

---

## 2. Changes from v0.1 (and why)

| v0.1 | v0.2 | Rationale |
|------|------|-----------|
| 7 weeks, 8 milestones | **5 days, 6 checkpoints** | The deadline moved |
| Learner Lab, USD 100 credits, 32 vCPU, t3.large | **Cloud Foundations sandbox: wiped per session, us-east-1, 9 instances, t3.medium ceiling** | The real environment |
| EKS sprint as the AWS story | **k3s on 3 EC2 instances, bootstrapped by cloud-init** | EKS and ECR are not available. Building the cluster is the replacement |
| ECR + `LabRole` for the registry | **GHCR only** | ECR unavailable; CI already had no AWS credentials |
| S3 remote state with native locking | **Local, disposable state (ADR-0005)** | The bucket is deleted with the account; local state is the correct choice |
| Next.js, 4 screens | **Jinja + HTMX, 3 screens** | Saves ~5 hours and ~400 MB; the UI is a view |
| Redis + ARQ worker | **In-process reconciler** | One less service; same separation of concerns |
| Alembic migrations | **`create_all` at startup** | Five tables, five days |
| Loki | **Cut** | Expensive in RAM on a 12 GB cluster; low marginal credibility |
| Chaos Mesh | **Scripted pod-kill and latency injection** | Chaos Mesh costs 2+ hours of CRD debugging for the same demo |
| Cluster Autoscaler, IRSA, ALB controller | **Documented only** | All require IAM writes |
| EKS `aws-auth` runbook | **k3s join-token and TLS SAN runbook** | Different failure modes |
| Cost guardrails via billing | **Modelled pricing + TTL reaper + budget block** | No billing console, and the account is wiped anyway |

---

## 3. Hard constraints (the part that changes everything)

### AWS Academy Cloud Foundations sandbox

| Constraint | Value | Consequence |
|------------|-------|-------------|
| Region | **us-east-1 only** | Every resource pins `us-east-1` |
| Lifetime | **Account wiped when the session timer hits 0:00** | Nothing persists; all AWS work must be rebuildable in one command |
| IAM | **Read-only**; `LabRole` and `LabInstanceProfile` pre-created; service-linked roles only | No IRSA, no OIDC, no per-app identity |
| EC2 | t2.nano to t3.medium; **9 instances max**; Amazon Linux AMIs only; EBS to 35 GB gp2; On-Demand only | 3 x t3.medium = 6 vCPU / 12 GB is the entire cloud |
| RDS | Single-AZ, nano to medium, PostgreSQL allowed, no enhanced monitoring | Too slow to rebuild each session; Postgres runs in-cluster |
| Route 53 | No domain registration | `sslip.io` or a raw public IP |
| VPC | **Not on the allowed list** | Assume the default VPC; probe before writing modules |

**Allowed:** EC2, EC2 Auto Scaling, Elastic Load Balancing, RDS, S3, CloudWatch,
CloudTrail, Lambda, SNS, SSM, CloudFormation, Elastic Beanstalk, CloudFront,
Route 53, KMS (list), IAM (read).

**Not available:** EKS, ECR, ECS, DynamoDB, API Gateway, CodeBuild,
CodePipeline, EventBridge, SQS. The container-orchestration services are the
whole list of casualties, and they are the ones a portfolio usually leans on.

### The cost question is now closed

v0.1 spent a section modelling EKS control-plane charges. That analysis is
obsolete: the account is deleted at session end, so there is nothing to leave
running and nothing to accumulate. The scarce resource is now **hours**, not
dollars. The only remaining cost rule is to avoid launching nine instances you
are not using.

### What "no IAM" costs, and what we document instead

| Production pattern | Needs IAM | Sandbox workaround | The doc that proves you know |
|--------------------|-----------|--------------------|------------------------------|
| Managed Kubernetes (EKS, IRSA) | yes | k3s on EC2, one instance profile | `docs/security/iam-design.md` |
| Per-app pod identity | yes | shared instance profile | ADR-0003 |
| GitHub Actions to AWS (OIDC) | yes | CI pushes GHCR; ArgoCD pulls | ADR-0004 |
| ALB Ingress Controller | yes | `ingress-nginx` behind an ELB, or node ports | `docs/architecture.md#ingress` |
| ExternalDNS and Route 53 records | yes | `sslip.io` hostnames | runbook |
| Cluster Autoscaler / Karpenter | yes | fixed 3 nodes, HPA only | `docs/cost-model.md` |
| Cost Explorer | yes | modelled pricing table | `docs/cost-model.md` |

Terraform references `LabRole` and `LabInstanceProfile` through `data` sources.
It never creates, attaches, or modifies an IAM resource.

### Before any Terraform, run the probe

```bash
bash scripts/aws-probe.sh | tee docs/aws-verification.md
```
It answers the one open question — whether VPC creation is permitted — and records the answer as evidence. Five minutes now, versus an afternoon lost to AccessDenied later.

```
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

The AWS topology (Day 5 only)
```mermaid


flowchart LR
  TF["terraform apply"] --> SG["security groups"]
  TF --> S1["k3s server<br/>t3.medium"]
  TF --> S2["k3s agents<br/>2 x t3.medium"]
  TF --> S3[("S3 bucket")]
  TF --> CW["CloudWatch logs"]
  S1 --> K["k3s cluster"]
  S2 --> K
  K --> P["CloudForge + ArgoCD + app"]
  IP["LabInstanceProfile"] -.-> S1
  IP -.-> S2
```
The same Helm charts and the same platform run on both clusters. Only the ingress layer and the storage class differ.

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
Modelled cost: config/pricing.yaml (vCPU-hour, GB-hour, ELB-hour) multiplied by requested resources and uptime, shown per environment in USD per month.
Idle detection: no requests in the window, so the environment is flagged and the UI suggests cleanup.
Budget: monthly_budget_usd per app; projected spend over budget blocks new environments with the same 409 mechanism as F3. Demo. Create three preview environments, show projected spend, show one go idle, watch the TTL deletion. Proves. FinOps thinking and lifecycle economics, and honesty: the model is labelled "modelled, not billed", with a paragraph on how you would wire Cost Explorer and budgets in a real account.
## 6. Repository layout
```text


cloudforge/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app factory, lifespan, middleware
│   │   ├── api/               # apps, environments, deployments, alerts,
│   │   │                      #   cost, webhooks, chaos, ui
│   │   ├── core/              # config, db, logging, metrics, security
│   │   ├── models/            # SQLAlchemy tables + Pydantic schemas
│   │   ├── services/          # k8s, renderer, deployer, gitops, slo, gate, cost
│   │   ├── worker/            # reconciler loop
│   │   └── templates/         # Jinja + HTMX UI
│   ├── tests/                 # unit + e2e (kind)
│   ├── Dockerfile
│   └── pyproject.toml
├── sample-app/                # demo tenant: /metrics, /slow, /fail
├── platform/
│   ├── charts/app-template/   # the chart every tenant app renders through
│   └── charts/cloudforge/     # the platform's own chart
├── gitops/
│   ├── argocd/                # app-of-apps, projects, RBAC
│   └── envs/                  # generated desired state, committed by the platform
├── infra/terraform/
│   ├── modules/
│   │   ├── compute/           # security groups, EC2, cloud-init, k3s bootstrap
│   │   ├── storage/           # S3 bucket
│   │   └── observability/     # CloudWatch log group
│   └── envs/aws-demo/
├── scripts/
│   ├── cloud-init/            # k3s server and agent bootstrap
│   └── aws-probe.sh           # capability probe, run before writing Terraform
├── policies/                  # Kyverno ClusterPolicies + negative tests
├── observability/
│   ├── prometheus/            # rules: sli, burn, alerts
│   └── grafana/               # dashboards as JSON
├── chaos/                     # experiments with written hypotheses
├── loadtest/                  # k6 scenarios
├── kind/cluster.yaml
├── docs/
│   ├── plan.md                # this file
│   ├── architecture.md
│   ├── adr/                   # 0001-0005
│   ├── runbooks/
│   ├── postmortems/
│   ├── security/iam-design.md
│   ├── aws-verification.md    # probe output
│   ├── cost-model.md
│   ├── demo-script.md
│   └── img/
├── .github/workflows/         # ci.yml, build.yml, e2e.yml
├── Taskfile.yml
└── README.md
```
## 7. Toolchain and Windows workflow
Relocate before writing code. This plan lives under C:\Users\Aagaman\OneDrive\Documents\.... It was silently corrupted twice during planning: markdown headings stripped, $ characters converted into math, table rows collapsed. That is OneDrive syncing a file under Documents, and it will do the same to .venv, node_modules, Docker build contexts and a multi-GB .git. Move to C:\dev\cloudforge. This is a correctness fix, not a performance tip.

Verified on this machine

| Tool | Version | Note |
| --- | --- | --- |
| Docker Desktop | installed, not running | Give it 6 GB RAM and 4 CPUs |
| kind | v0.33.0-alpha | Pin a stable release in preflight |
| kubectl | v1.34.1 | fine |
| Terraform | v1.15.9 | fine |
| Helm | v4.2.2 | Pin 3.16 if a chart misbehaves |
| Python | 3.12.0 | via py -3.12 if the Store stub wins |
| Node | v22.23.0 | not needed for the build |
| git | 2.54.0 | fine |
Missing, installed by scripts/preflight.ps1 and version-asserted: task, trivy, syft, k6, tflint, checkov, conftest, gitleaks, argo.

Taskfile entrypoints

```text


task up          # kind + ingress + platform + ArgoCD + Prometheus (idempotent)
task down        # destroy the local cluster
task dev         # api with hot reload, against the cluster
task test        # unit tests, lint, policy tests
task e2e         # kind-based end-to-end
task demo        # seed data, open the browser, print the demo script
task aws:up      # terraform apply (warns that the account is ephemeral)
task aws:down    # terraform destroy, requires --yes
```
## 8. Milestones
Six checkpoints across five days, roughly nine hours each. Every one ends with something you can show someone.

### Day 0 — tonight, 60 minutes. Relocate the repo. Start Docker Desktop with 6 GB and 4 CPUs. Pre-pull python:3.12-slim, postgres:16-alpine, kindest/node:v1.31.0, prom/prometheus, grafana/grafana. Create the GitHub repository public (ArgoCD then needs no credentials). Install the missing CLIs. Run scripts/aws-probe.sh and save the output to docs/aws-verification.md. That probe decides the shape of Day 5.

| # | Day | Focus | Exit criteria |
| --- | --- | --- | --- |
| D1 | Nov 3 | Docker + application foundation | compose up serves /health; 15 tests pass; CI green; volume survives a restart |
| D2 | Nov 4 | Kubernetes + Helm | task up in under 8 minutes; register and deploy an app; it is reachable on a real URL |
| D3 | Nov 5 | ArgoCD + observability | A git commit is the only thing that changes the cluster; Grafana shows RPS, p95 and error ratio per environment |
| D4 | Nov 6 | Reliability, CI security, previews | A deploy is refused with 409 on the error budget; a PR produces and then deletes a preview environment; Trivy blocks a CRITICAL CVE |
| D5 | Nov 7 | Terraform, AWS, portfolio | terraform apply yields a 3-node k3s cluster in under 8 minutes; the platform runs on it; the video is recorded; v1.0.0 is tagged |
Definition of done for every day: tests added, main green, one screenshot in docs/img/, and five lines in docs/log.md recording what broke and how you found it. That log becomes the postmortem and the interview material.

Deferral order — nothing is deleted from scope, these simply slip to the evening or the week after the deadline. Work top to bottom:

Working task up, dashboard and deploy flow
README, architecture diagrams, demo video
SLO engine and release gate
Actions build, scan and SBOM
Preview environments
Grafana dashboards
Terraform and the AWS sprint
Chaos experiments
Kyverno policies
Cost guardrails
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
| Five-day scope overruns | high | high | Pre-decided deferral order in §8; cut features, never the demo |
| ArgoCD git-commit path is fiddly | medium | medium | Fall back to helm upgrade --install; keep gitops as rendered state and demonstrate sync manually |
| k3s agents never join | medium | medium | Retry loop in cloud-init before the join; verify with kubectl get nodes before anything else |
| Sandbox session expires mid-apply | medium | medium | Apply in stages, local disposable state, re-apply from scratch |
| Probe reveals VPC creation is blocked | medium | low | Default VPC and security groups only — already the assumed design |
| Losing EKS from the CV | medium | medium | ADR-0003 plus iam-design.md: name the gap and ship the design |
| Helm 4 breaks a chart | medium | low | Pin Helm 3.16 in preflight |
| Ports 80 and 443 already in use | medium | low | netstat before task up; remap the kind host ports |
| *.localhost does not resolve in curl | high | low | curl --resolve in every script, from Day 2 |
## 11. Portfolio artifacts checklist
 README.md: hero diagram, 60-second GIF, "what this demonstrates" table, quickstart
 5 ADRs with real tradeoffs
 4 runbooks
 1 real postmortem with a timeline and action items
 docs/security/iam-design.md: the IRSA and OIDC design the sandbox forbids
 docs/aws-verification.md: probe output, plus why EKS was replaced
 docs/cost-model.md: measured session costs and the modelled pricing table
 5-minute demo video and docs/demo-script.md
 Green CI badge including the kind-based e2e job
 Release v1.0.0, repo topics, social preview image
The three interview stories this buys you
"I built a self-service platform where the API never touches the cluster — it commits desired state and ArgoCD converges." Gives you platform engineering, GitOps and reconciliation.
"A deploy of mine was blocked by my own error budget, and I wrote the postmortem explaining why that was correct." Gives you SRE judgment rather than tool memorisation.
"My sandbox had no EKS, ECR or IAM writes, so here is what I built instead and here is the managed-Kubernetes design I would ship in a real account." Gives you the senior signal: knowing precisely what you could not do, and why.
## 12. Open questions
Relocate to C:\dev\cloudforge — confirm. It is the cheapest risk reduction in this document, and the corruption is no longer hypothetical.
Domain? Without one we use sslip.io on AWS and *.localhost locally. With one (about USD 10 a year) the demo gets real TLS and real hostnames.
Probe results. If VPC creation is permitted, do we add a dedicated VPC or stay on the default one? Default is simpler and the answer is likely "no".
ShipGate alternative. A blue/green deployment platform on ALB and Auto Scaling is the fallback if you would rather have AWS depth than platform depth. Not started; say the word.
## 13. Immediate next step
D1 / Lesson 1. Build the foundation: FastAPI with /health, /readyz and /metrics; Postgres behind a flag; a multi-stage non-root Dockerfile; pytest; CI skeleton; scripts/preflight.ps1; ADR-0001. Nothing AWS, nothing Terraform, nothing Kubernetes.

Target response:

```json
{ "status": "healthy", "service": "cloudforge", "version": "1.0.0" }
```


