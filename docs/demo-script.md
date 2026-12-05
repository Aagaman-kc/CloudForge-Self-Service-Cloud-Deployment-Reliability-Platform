# CloudForge Demo Script

## Objective

Demonstrate the main CloudForge workflows in a short technical walkthrough.

The demonstration should show actual implemented functionality and avoid presenting planned features as completed.

## 1. Introduction

Explain that CloudForge is a self-service deployment and reliability platform for Kubernetes.

Introduce the main technologies:

- FastAPI.
- PostgreSQL.
- Kubernetes.
- Helm.
- ArgoCD.
- Prometheus.
- Grafana.
- Terraform.
- AWS EC2 and k3s.

## 2. Start the Local Environment

Run:

```powershell
task up
```

Explain that the local environment uses kind.

## 3. Verify the Platform

Run:

```powershell
task e2e
```

Open the FastAPI documentation:

```text
http://cloudforge.localhost/docs
```

Show the available API endpoints and explain the deployment workflow.

## 4. Demonstrate GitOps

Open the ArgoCD dashboard.

Explain:

1. CloudForge writes desired state to Git.
2. ArgoCD observes the repository.
3. ArgoCD reconciles Kubernetes resources.
4. Application state can be inspected through ArgoCD.

## 5. Demonstrate Reliability Controls

If the SLO failure simulation is configured and verified:

1. Show the initial deployment decision.
2. Generate simulated application failures.
3. Show the resulting Prometheus metrics.
4. Submit another deployment request.
5. Show the expected rejection when the configured error-budget threshold is breached.

Do not claim a successful HTTP 409 demonstration unless it has been tested against the current implementation.

## 6. Demonstrate Observability

Show Prometheus targets and relevant metrics.

Open Grafana and explain how application metrics are visualized.

## 7. Demonstrate AWS Infrastructure

Show the Terraform configuration under:

```text
infra/terraform/
```

Explain how Terraform provisions EC2 instances and how cloud-init installs k3s.

If the AWS environment is available, show:

```powershell
kubectl get nodes -o wide
```

The expected cluster contains one server and two agent nodes.

## 8. Explain Engineering Decisions

Highlight:

- Why the API does not directly apply application manifests.
- Why Git is the desired-state source of truth.
- Why ArgoCD handles reconciliation.
- Why the project uses a reusable Helm chart.
- Why reliability signals influence deployment decisions.
- Why EKS and IRSA remain documented future work.

## 9. Close

Summarize the project as an end-to-end demonstration of platform engineering, Kubernetes, GitOps, infrastructure automation, and SRE principles.

Mention limitations honestly and identify future improvements.
