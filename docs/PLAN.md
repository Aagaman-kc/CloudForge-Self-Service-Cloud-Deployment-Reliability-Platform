# CloudForge — Build Plan (v0.1)
> Self-service deployment & reliability platform.
> Target: a portfolio project a hiring manager reads for 3 minutes and believes.
Status: draft for discussion. Nothing here is final until you say so.
---
## 0. TL;DR of the decisions
| # | Decision | Why |
|---|----------|-----|
| 1 | **kind is the daily driver**, not EKS | EKS control plane alone would eat your entire $100 credit pool (math in §3) |
| 2 | **AWS is a bounded sprint**, not a home | 4–6 live EKS sessions, ~$1.35 each, destroy the same day |
| 3 | **GitOps is the deploy mechanism**, the API never runs `kubectl apply` on workloads | This is the single biggest "I understand platform engineering" signal in the repo |
| 4 | **3 features done deeply, 2 done thin** | Five half-features reads as a tutorial; three finished ones read as engineering |
| 5 | **Zero IAM writes**, and an `iam-design.md` that describes the production design we cannot build | Turns the sandbox limit into evidence you know what production looks like |
| 6 | **Everything demoable every week** | Partial completion must still be a working repo, not a half-built one |
| 7 | Taskfile, not Makefile, as the entrypoint | You have no `make`, no WSL; `task` is a single Windows-native binary |
---
## 1. What we are actually optimizing for
A recruiter spends ~30 seconds. A hiring manager spends ~3 minutes. An engineer
who might interview you spends ~15 minutes. Each needs a different artifact:
| Reader | Artifact that wins | Effort | Priority |
|--------|--------------------|--------|----------|
| Recruiter | README hero: one diagram, one GIF, one sentence | 3h | P0 |
| Hiring manager | "What this demonstrates" table + `task up` that works | 6h | P0 |
| Engineer | ADRs, runbooks, SLO math, honest tradeoffs | spread out | P0 |
| Interviewer | 5-min live demo you can repeat from memory | 4h | P1 |
The project is **not** the deliverable. The repository, the documentation and the
demo are the deliverable. A perfect cluster nobody can reproduce is worth zero.
Non-negotiables, so we don't drift:
- `git clone && task up` works on a clean machine with Docker installed.
- Every milestone leaves `main` green and demoable.
- No secrets in git. Ever. One leaked key in the history is fatal to the story.
- Every "we can't do X in the sandbox" has a written production design for X.
---
## 2. Changes to the original plan (and why)
I'm keeping the shape of your plan. These are the edits:
| Original | Change | Rationale |
|----------|--------|-----------|
| Next.js dashboard, full feature surface | **Next.js kept, hard-capped at 4 screens** | The UI is the face of the demo, so it stays. But it is capped so it can't eat the schedule. |
| Loki in the core stack | **Loki = stretch goal** | Grafana's log panel already sells the story. Loki adds ~2 components and RAM for little marginal credibility. |
| 10–12 weeks | **7 weeks at 5h/day**, 8 milestones | Your 5h/day answer plus ruthless sequencing. |
| Terraform → EKS → install everything | **Terraform → EKS → deploy, demo, destroy, in one session** | See §3. The cluster is a demo target, not a dev environment. |
| "Cost guardrails" using AWS billing | **Modelled cost + TTL reaper + idle detection** | Learner Lab has no billing console or Cost Explorer. Model it honestly and document the real wiring. |
| Celery | **ARQ** | Async-native, lighter, fewer moving parts than Celery + broker config. |
| `make` targets | **Taskfile** `task up` | No `make` on your machine, no WSL. |
| All 5 advanced features equal weight | **Preview envs, Reliability, Security deep; Chaos + Cost thin** | Reliability + security are the hardest to fake and the most asked about. |
---
## 3. Hard constraints (the part that changes everything)
### AWS Academy Learner Lab — Foundation Services
Confirmed: **$100 credits**, **4-hour sessions that stop running systems**,
**us-east-1 or us-west-2 only**, **max 32 vCPU**, **On-Demand only**,
**t3.large ceiling**, **no IAM creation/simulation** (a pre-made `LabRole` exists),
**no billing console**, **no Marketplace**. See the
[restriction summary](https://cyberlab.pacific.edu/courses/comp175/resources/aws-academy)
and the [educator guide](https://its.ucsc.edu/fitc/images/aws-academy-learner-lab-educator-guide.pdf).
### The credit math that decides the architecture
EKS bills its control plane **$0.10/hour, continuously** — it is a managed service,
not an EC2 instance, so ending a lab session does **not** stop that meter. EC2
instances *are* stopped between sessions.
| If EKS stays up for… | Control plane cost | Verdict |
|----------------------|--------------------|---------|
| 1 day | $2.40 | fine |
| 4-hour session | $0.40 | fine |
| 1 week | $16.80 | uncomfortable |
| 6 weeks (the project) | **$100.80** | **the entire budget, before a single node** |
Add two `t3.large` nodes left running and you are at ~$270 for six weeks.
**Conclusion:** "keep a real EKS cluster alive while building" is not affordable at
any time-per-day rate. What *is* affordable:
| Mode | What runs | Cost | Use it for |
|------|-----------|------|------------|
| **kind** (default) | local 3-node cluster | $0 | 80% of development, all CI e2e tests |
| **k3s on EC2** (Terraform) | real VPC + EC2 + k3s | ~$0.08/h, ~$0.33 per 4h session, ~$0 stopped | "does this actually work on AWS" checks, real remote cluster |
| **EKS sprint** (Terraform) | VPC + EKS + 2×t3.large + NAT + ELB | ~$1.35 per 4h session | 4–6 sessions total: build the story, record the demo, screenshot it, destroy |
Budget: ~$6 for EKS sprints + ~$5 for k3s EC2 + ~$4 slack = **$15 of $100**, and
the remaining $85 is insurance you will need for one forgotten `destroy`.
**Rule enforced in the repo:** `task aws:up` refuses to run unless
`CF_AWS_TTL_HOURS` is set, and `task aws:down` prints the exact resources it will
delete and requires `--yes`. Plus a `docs/runbooks/aws-cost-emergency.md`.
### What "no IAM" actually costs us, and what we document instead
| Production pattern | Needs IAM | Sandbox workaround | The doc that proves you know |
|--------------------|-----------|--------------------|------------------------------|
| IRSA for per-app pod identity | yes | one `LabRole` on the node group | `docs/security/iam-design.md` |
| GitHub Actions → AWS (OIDC) | yes | CI pushes **GHCR**; ArgoCD **pulls** | `docs/adr/0004-ghcr-not-ecr.md` |
| AWS Load Balancer Controller | yes | `ingress-nginx` + Classic ELB | `docs/architecture.md#ingress` |
| EBS CSI dynamic PVCs | usually | try node-IMDS fallback, else `emptyDir` | `docs/adr/0006-storage-on-eks.md` |
| ExternalDNS / Route53 | yes | `sslip.io` / `nip.io` hostnames | runbook |
| Cluster Autoscaler / Karpenter | yes | fixed node group + HPA only | `docs/cost-model.md` |
| Cost Explorer, CloudTrail, Config | partial | modelled cost + app-level audit log | `docs/cost-model.md` |
Terraform will *reference* the pre-existing `LabRole` via `data` sources. It will
never create, attach, or modify an IAM resource. If you don't want even that
reference, EKS is off the table entirely and we move to k3s-on-EC2 only.
---
## 4. Architecture
Two planes. This distinction is the whole point of the project.
```mermaid
flowchart TB
  subgraph CP["Control plane (runs in-cluster, or locally)"]
    API["api — FastAPI<br/>REST + webhooks + UI"]
    WK["worker — ARQ<br/>render, commit, reconcile"]
    RC["reconciler — loop<br/>drift, TTL, SLO gates"]
    PG[("postgres<br/>apps, envs, deploys, audit")]
    RD[("redis<br/>queue + cache")]
    API --> RD --> WK
    WK --> PG
    RC --> PG
  end
  subgraph GITOPS["Desired state"]
    GIT[("gitops branch<br/>Application CRs + values")]
  end
  subgraph ARGO["ArgoCD"]
    AD["app-of-apps<br/>sync + drift detect"]
  end
  subgraph WP["Workload plane"]
    NS1["ns cf-web-prod<br/>quota, limitrange, netpol"]
    NS2["ns cf-web-pr-42<br/>TTL 72h"]
    NS3["ns cf-api-prod"]
  end
  subgraph OBS["Observability"]
    PROM["Prometheus"]
    GRAF["Grafana"]
    AM["Alertmanager"]
  end
  WK -- "commit desired state" --> GIT
  GIT --> AD
  AD -- "sync" --> NS1
  AD -- "sync" --> NS2
  AD -- "sync" --> NS3
  NS1 -- "ServiceMonitor" --> PROM
  PROM --> GRAF
  PROM -- "SLI / burn rate" --> RC
  RC -- "block promote" --> API
```
**The rule that makes this a platform and not a script:** the control plane never
mutates the workload plane directly. It writes desired state to git; ArgoCD
converges. Every deploy is therefore reviewable, revertable, and auditable by
construction.
**Dogfooding:** CloudForge is deployed by CloudForge. The platform manages itself
as `cf-cloudforge-prod`. Great demo line, and a real integration test.
### Control-plane data model
```
apps(id, name, repo_url, default_branch, port, health_path,
     slo_target_pct, monthly_budget_usd, owner)
environments(id, app_id, name, kind[prod|staging|preview], ttl_expires_at,
     namespace, host, status, created_by)
deployments(id, env_id, git_sha, image_digest, status[pending|progressing|
     healthy|failed|rolled_back], started_at, finished_at, actor, reason)
events(id, deployment_id, ts, type, message, payload_json)   -- audit log
slo_samples(id, env_id, ts, availability, latency_p95_ms, budget_remaining_pct)
```
Every mutation writes an `event` with an `actor`. That audit trail is a cheap,
very visible platform-engineering credential.
### Deploy sequence
```mermaid
sequenceDiagram
  participant U as User / PR
  participant A as api
  participant Q as redis
  participant W as worker
  participant G as gitops
  participant R as ArgoCD
  participant K as cluster
  U->>A: POST /apps/{id}/deployments
  A->>A: policy gate (security, budget, SLO budget)
  A->>Q: enqueue deploy
  A-->>U: 202 + deployment_id
  Q->>W: job
  W->>G: commit values.yaml + Application CR
  G->>R: webhook / poll
  R->>K: sync
  W->>K: watch rollout status
  alt healthy before timeout
    W->>A: status=healthy
  else failed / SLO burn during bake
    W->>G: revert commit
    W->>A: status=rolled_back + event
  end
```
---
## 5. Feature specifications
Each feature states: the problem, the design, the demo, and what it proves. If a
feature can't answer all four, it gets cut.
### F1 — Self-service deployment with GitOps delivery *(core)*
**Problem.** Developers hand-edit YAML and `kubectl apply` from laptops.
**Design.** App registration → namespaced quota/limitrange/netpol/SA →
Helm `app-template` chart render → commit to `gitops/envs/<app>/<env>/` →
ArgoCD `Application` (auto-sync, self-heal, prune off) → rollout watch →
health verdict. Rollback = revert the commit (or `helm rollback` fallback).
**Demo.** Register an app in the UI, watch the namespace appear, the ArgoCD card
turn green, the URL go live.
**Proves.** Multi-tenancy, Helm templating, RBAC/quota, GitOps, rollout
semantics, drift detection.
### F2 — Preview environment per pull request *(deep)*
**Problem.** Reviewers test on shared staging.
**Design.** HMAC-verified GitHub webhook on `pull_request` (`opened`,
`synchronize`, `closed`). Creates `cf-<app>-pr-<n>` with TTL 72h and host
`pr-<n>.preview.<base>`, carries the PR's image tag, comments the URL back on the
PR, and deletes the namespace + Application on close/merge. Stale sweep by the
reconciler every 10 minutes.
**Demo.** Open a PR, get a live environment and a bot comment; close it, watch it
vanish.
**Proves.** Webhooks, lifecycle automation, DNS naming, namespace-per-tenant,
idempotency (the hard part: duplicate deliveries).
### F3 — Reliability engine: SLOs, error budgets, release gates *(deep)*
**Problem.** "Is it safe to ship?" is answered by vibes.
**Design.**
- SLIs from Prometheus:
  `availability = 1 - rate(5xx)/rate(total)`,
  `latency = histogram_quantile(0.95, ...)`.
- SLO: 99.5% availability / 300ms p95 over a rolling 7-day window (shortened from
  28d for demo purposes — documented as such).
- Burn-rate alerts using the multi-window pattern (1h+5m at 14.4×, 6h+30m at 6×).
- Budget arithmetic in the reconciler every minute into `slo_samples`.
- **Release gate:** promotion returns `409` if budget remaining < 10% or current
  burn > 2×, unless `force=true` with a written `reason` that lands in `events`.
**Demo.** k6 load with an induced 500-error flag. Burn alert fires, the Grafana
burn-down dashboard goes vertical, the next deploy is *refused* by the platform.
Roll back; budget recovers.
**Proves.** SLI/SLO/error-budget literacy, PromQL, alert design that doesn't
suck, release engineering, and the discipline to block your own deploy.
### F4 — Security gatekeeper *(deep)*
**Problem.** Unsigned, unscanned, privileged images reach production.
**Design.**
- CI: `trivy fs` (deps/secrets/misconfig) → `trivy image` (fail on CRITICAL) →
  `syft` SPDX SBOM → `cosign` keyless signature via GitHub OIDC → push GHCR.
- Cluster: Kyverno policies — no `:latest`, digest-or-signature required,
  resource limits required, non-root, no privileged/hostPath, no `:latest`.
- Policy tests: `conftest` unit tests asserting each policy allows/denies a
  fixture. Policies without tests don't count.
- Terraform: `checkov` + `tflint` in CI.
**Demo.** Push a deliberately bad manifest; show the admission rejection; show a
CRITICAL CVE failing CI; show `cosign verify`.
**Proves.** DevSecOps, supply chain, admission control as code, and that you
treat policy like software.
### F5 — Chaos lab *(thin but real)*
**Design.** Chaos Mesh (`PodChaos`, `NetworkChaos` latency) driven from the API
with a duration and a blast-radius label selector. Experiments are files in
`chaos/`, versioned, with a hypothesis written at the top.
**Demo.** Under k6 load: kill 50% of pods → PDB + readiness keep availability
above SLO → auto-recovery. Then 500ms latency → p95 breaches → burn alert →
postmortem written.
**Proves.** Hypothesis-driven chaos, blast radius control, and that you can
connect an experiment to an SLO.
### F6 — Cost guardrails *(thin but real)*
**Design.**
- TTL reaper: `cloudforge.io/ttl-hours` annotation, reconciler deletes and logs.
- Modelled cost: `config/pricing.yaml` (vCPU-hour, GB-hour, ELB-hour, NAT-hour)
  × requested resources × uptime → $/month per environment, shown in UI.
- Idle detection: no requests in 24h → `idle` badge + suggested cleanup.
- Budget: `monthly_budget_usd` per app; projected spend over budget blocks new
  environments (409, same gate mechanism as F3).
**Demo.** Create three preview envs, show projected spend, show one go `idle`,
watch TTL deletion.
**Proves.** FinOps thinking, lifecycle economics, and honesty — the cost model is
labelled "modelled, not billed" with a section on how you'd wire Cost Explorer +
CUR + budgets in a real account.
---
## 6. Repository layout
```text
cloudforge/
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI app factory
│   │   ├── api/               # routers: apps, envs, deployments, chaos, cost, webhooks
│   │   ├── core/              # config, db, security, logging, metrics
│   │   ├── models/            # SQLAlchemy + Pydantic schemas
│   │   ├── services/          # gitops writer, helm renderer, k8s client, slo engine
│   │   ├── worker/            # ARQ tasks + reconciler loop
│   │   └── templates/         # Jinja (fallback UI / error pages)
│   ├── tests/                 # unit + integration + e2e (kind)
│   ├── alembic/               # migrations
│   ├── Dockerfile
│   └── pyproject.toml
├── frontend/                  # Next.js, 4 screens max
├── platform/
│   ├── charts/app-template/   # the chart every tenant app renders through
│   └── charts/cloudforge/     # the platform's own chart
├── gitops/
│   ├── argocd/                # app-of-apps, projects, RBAC
│   └── envs/                  # generated desired state (committed by the platform)
├── infra/terraform/
│   ├── modules/{network,eks,ecr,k3s-ec2}
│   └── envs/aws-demo/
├── policies/                  # Kyverno ClusterPolicies + conftest fixtures/tests
├── observability/
│   ├── prometheus/            # rules: sli, burn, alerts
│   ├── grafana/               # dashboards as JSON
│   └── loki/                  # stretch
├── chaos/                     # experiment manifests + hypotheses
├── loadtest/                  # k6 scenarios
├── scripts/                   # preflight, aws-guard, ps1 + sh helpers
├── docs/
│   ├── plan.md                # this file
│   ├── architecture.md
│   ├── adr/
│   ├── runbooks/
│   ├── postmortems/
│   ├── security/
│   ├── cost-model.md
│   ├── demo-script.md
│   └── img/
├── .github/workflows/
├── Taskfile.yml
└── README.md
```
---
## 7. Toolchain and Windows workflow
**Day 0 — relocate the repo.** This plan is being written under
`C:\Users\Aagaman\OneDrive\Documents\...`. Do **not** build there. OneDrive will
sync `node_modules`, `.venv`, Docker build contexts and a multi-GB `.git`, and it
will corrupt file locks during builds. Move to `C:\dev\cloudforge`.
**Pinned toolchain.** Verified present: kind 0.33 (alpha — pin to a stable 0.30+),
kubectl 1.34, Terraform 1.15.9, Helm 4.2.2 (pin 3.16 if any chart misbehaves),
Python 3.12, Node 22, git 2.54. Missing: `task`, `trivy`, `syft`, `cosign`,
`k6`, `tflint`, `checkov`, `conftest`, `argo` CLI. All installed via
`winget`/`scoop` by `scripts/preflight.ps1`, which also asserts versions and
fails loudly on drift.
**Taskfile entrypoints.**
```
task up          # kind cluster + platform + prometheus + argocd (idempotent)
task down        # destroy local cluster
task dev         # api with hot reload against the cluster
task test        # unit + policy + lint
task e2e         # kind-based end-to-end
task demo        # seed data, open browser, print demo script
task aws:up      # terraform apply (requires CF_AWS_TTL_HOURS)
task aws:down    # terraform destroy (requires --yes)
```
---
## 8. Milestones
Eight milestones, each ending in something you can show someone. At 5h/day this
is ~7 weeks; if you slip, the repo is still coherent at every line.
| # | Milestone | Deliverable | Exit criteria |
|---|-----------|-------------|---------------|
| **M0** | Foundation | FastAPI `/health`, Dockerfile, pytest, ADR-0001, CI skeleton, `task up` stub | `docker run` serves `/health`; CI green; **Lesson 1 complete** |
| **M1** | Control plane + direct deploy | Postgres, Redis/ARQ, CRUD API, worker, `app-template` chart, deploy to kind, dashboard v0 | Register + deploy a sample app end-to-end; e2e test passes in CI |
| **M2** | GitOps | ArgoCD app-of-apps, worker commits desired state, sync status in API, rollback | Cluster state is reproducible from git alone; `git revert` rolls back |
| **M3** | Observability | kube-prometheus-stack, ServiceMonitor in chart, 3 Grafana dashboards as code | Golden signals visible per env; alerts route to Alertmanager |
| **M4** | Reliability engine | SLO config, recording + burn rules, budget API, release gate, burn dashboard | A deploy is **refused** by the budget gate; postmortem #1 written |
| **M5** | Preview envs | Webhook, HMAC verify, PR comment, TTL + stale sweep | Opening a PR yields a URL; closing it deletes the namespace |
| **M6** | Security + chaos | Trivy/syft/cosign pipeline, Kyverno + conftest tests, Chaos Mesh experiments | Bad manifest rejected; CRITICAL CVE blocks release; chaos run produces a graph |
| **M7** | Cost + AWS | TTL reaper, pricing model, idle detection, Terraform VPC/EKS/ECR, EKS sprint | Platform runs on EKS; demo recorded; `terraform destroy` verified clean |
| **M8** | Portfolio pass | README, diagrams, demo video, `docs/demo-script.md`, release v1.0.0 | A stranger can `clone → task up → see it work` |
**Definition of done for every milestone:** ADR or doc updated, tests added,
`main` green, and one screenshot or GIF committed to `docs/img/`.
---
## 9. Quality gates
- `ruff` + `mypy` clean on `backend/`; `eslint` + `tsc` on `frontend/`.
- Coverage ≥ 70% on `backend/app/services` (the logic that matters), not on glue.
- `helm lint` + `kubeconform` on rendered manifests.
- `conftest` policy tests must fail when a policy is deleted (mutation check).
- No `latest` tags, no plaintext secrets, no `hostPath`, no privileged pods.
- Terraform: `fmt`, `validate`, `tflint`, `checkov` — all in CI.
---
## 10. Risk register
| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Forgetting `terraform destroy`, burning $100 | high | fatal | TTL env var gate, `aws:down` with --yes, cost runbook, weekly credit check |
| Scope creep into a 12-week project | high | high | Milestone gates; anything not in §5 gets cut, not deferred |
| ArgoCD + generated git commits get fiddly | medium | medium | Fallback: platform renders and applies via k8s API for M1–M2, GitOps added in M2 as a strictly separate writer |
| Windows/OneDrive/Docker friction | medium | medium | Relocate off OneDrive; Docker Desktop must be running; all scripts PowerShell-clean |
| Helm 4 incompatibility with charts | medium | low | Pin Helm 3.16 in `scripts/preflight.ps1` |
| EKS `aws-auth` / LabRole confusion costs a session | high | low | Documented in `docs/runbooks/eks-first-boot.md`; one LabRole maps to `system:masters` |
| No domain → TLS trouble on AWS | medium | low | `sslip.io` + cert-manager HTTP-01; otherwise HTTP for the demo and note it |
| 4-hour session kills a `terraform apply` mid-flight | medium | medium | Apply in stages; state is in S3 with native locking; re-auth and continue |
---
## 11. Portfolio artifacts checklist
- [ ] `README.md`: hero diagram, 60s GIF, "what this demonstrates" table, quickstart
- [ ] 5–8 ADRs with real tradeoffs
- [ ] 6 runbooks including one cost emergency
- [ ] 1 real postmortem with a timeline and action items
- [ ] `docs/security/iam-design.md`: the production design the sandbox forbids
- [ ] `docs/cost-model.md` with measured session costs
- [ ] 5-minute demo video + `docs/demo-script.md`
- [ ] Green CI badge including a kind-based e2e job
- [ ] Release `v1.0.0`, repo topics, social preview image
### The three interview stories this buys you
1. **"I built a self-service platform where the API never touches the cluster — it
   commits desired state and ArgoCD converges."** → platform engineering, GitOps,
   reconciliation.
2. **"A deploy of mine was blocked by my own error budget, and I wrote the
   postmortem for why it was correct."** → SRE judgment, not tool memorisation.
3. **"My sandbox forbade IAM, so here is the IRSA + OIDC design I would ship, and
   here is exactly why each addon needed it."** → senior signal: knowing what you
   couldn't do and why.
---
## 12. Open questions
1. **Relocate to `C:\dev\cloudforge` — confirm.** It is the single cheapest risk
   reduction in this document.
2. **ECR or GHCR only?** GHCR is required by the no-OIDC constraint; ECR adds a
   registry + scan-on-push story for ~$0.10/GB/month. My call: create ECR,
   document it, push to it once from the lab shell, keep CI on GHCR.
3. **Domain?** Without one we use `sslip.io`. With one (~$10/yr) the demo looks
   materially more real: real TLS, real hostnames. Your call.
4. **Loki in or out?** In = nicer log demo, +~400MB RAM. Out = simpler. Default:
   out for v1, revisit at M3.
---
## 13. Immediate next step
**M0 / Lesson 1.** Build the foundation: FastAPI service with `/health`,
`/readyz`, `/metrics`; Postgres connection behind a flag; Dockerfile (multi-stage,
non-root, pinned base); pytest; CI skeleton; `scripts/preflight.ps1`; ADR-0001.
Nothing AWS, nothing Terraform, nothing Kubernetes.
Target response:
```json
{ "status": "healthy", "service": "cloudforge", "version": "1.0.0" }
```