# CloudForge Architecture

## Overview

CloudForge is a self-service deployment and reliability platform for Kubernetes.

The platform uses a control-plane architecture. FastAPI manages deployment requests and writes desired application state to Git. ArgoCD observes the repository and reconciles Kubernetes resources.

## High-Level Architecture

```mermaid
flowchart TB
    DEV["Developer"]
    API["FastAPI Control Plane"]
    DB[("PostgreSQL")]
    GIT[("GitOps Repository")]
    ARGO["ArgoCD"]
    K8S["Kubernetes Cluster"]
    PROM["Prometheus"]
    GRAF["Grafana"]

    DEV --> API
    API <--> DB
    API --> GIT
    GIT --> ARGO
    ARGO --> K8S
    K8S --> PROM
    API --> PROM
    PROM --> GRAF
```

## Main Components

| Component | Responsibility |
|---|---|
| FastAPI | Deployment requests and platform APIs |
| PostgreSQL | Applications, environments, deployments, and events |
| Policy Engine | Evaluates configured deployment conditions |
| GitHub | Stores desired application state |
| ArgoCD | Reconciles Kubernetes against Git |
| Helm | Packages reusable Kubernetes application templates |
| Prometheus | Collects metrics and provides SLI data |
| Grafana | Visualizes metrics |
| Terraform | Provisions AWS infrastructure |
| cloud-init | Bootstraps EC2 instances |

## Deployment Workflow

1. Developer sends a deployment request.
2. FastAPI validates the request.
3. Configured security, cost, and reliability checks are evaluated.
4. The platform renders Helm configuration.
5. Desired state is committed to Git.
6. ArgoCD detects the repository change.
7. ArgoCD reconciles Kubernetes resources.
8. The platform tracks deployment status.

## Architectural Principle

The API does not directly apply application manifests to Kubernetes.

The API manages deployment intent. Git stores desired state. ArgoCD performs reconciliation.

This separation improves auditability and makes deployment changes reviewable through Git history.

## Infrastructure Environments

- Local development: kind.
- AWS demonstration: three-node k3s cluster on EC2.
- Future extension: Amazon EKS.

## Observability

Prometheus collects application metrics. Grafana provides dashboards. The platform uses configured Prometheus queries to evaluate reliability conditions.

## Design Considerations

- Git is the desired-state source of truth.
- ArgoCD handles workload reconciliation.
- Helm provides reusable application packaging.
- PostgreSQL stores platform metadata.
- The current background reconciler runs in the FastAPI process.
- Production deployment requires additional security, availability, and scaling validation.
