# NOTE 5 — GITOPS, ARGOCD, PROMETHEUS & GRAFANA
#
# Project: CloudForge
# Learning Phase: D3
# Environment: Windows PowerShell + Docker Desktop + kind
#
# ============================================================
# TABLE OF CONTENTS
# ============================================================
#
# 01. Introduction and learning objectives
# 02. Understanding GitOps
# 03. Understanding the D3 architecture
# 04. Installing ArgoCD
# 05. Understanding ArgoCD components
# 06. Fixing the ApplicationSet CRD issue
# 07. Accessing the ArgoCD dashboard
# 08. Connecting a private GitHub repository
# 09. Understanding GitOps directory structure
# 10. Creating ArgoCD Applications
# 11. Moving from Helm to ArgoCD
# 12. Understanding synchronization
# 13. The GitOps practical demonstration
# 14. Understanding self-healing and pruning
# 15. Introduction to observability
# 16. Installing Prometheus and Grafana
# 17. Understanding ServiceMonitor
# 18. Configuring CloudForge metrics scraping
# 19. Configuring sample-app metrics scraping
# 20. Understanding PromQL
# 21. Building a Grafana dashboard
# 22. Generating traffic for visualization
# 23. Complete project file structure
# 24. Verification runbook
# 25. Troubleshooting guide
# 26. Important concepts and terminology
# 27. Interview preparation
# 28. What D3 unlocks in D4
# 29. Complete architecture diagram
# 30. Learning outcomes and final summary
#
# ============================================================
# 01. INTRODUCTION AND LEARNING OBJECTIVES
# ============================================================

## What is D3?

In D1 and D2, we learned how to containerize and deploy CloudForge
using Docker, Kubernetes, and Helm.

In D3, we introduce two important capabilities:

1. GitOps using ArgoCD.
2. Observability using Prometheus and Grafana.

These tools move our platform closer to a production-style
deployment and monitoring architecture.

## What we are building

Our D3 architecture:

Developer
    |
    | Git push
    v
GitHub Repository
    |
    | ArgoCD watches Git
    v
ArgoCD
    |
    | Renders Helm charts
    v
Kubernetes Cluster
    |
    +-----------------------------+
    |                             |
    v                             v
CloudForge API               Sample App
    |                             |
    +-------------+---------------+
                  |
                  | /metrics
                  v
              Prometheus
                  |
                  | PromQL queries
                  v
               Grafana
                  |
                  v
          Monitoring Dashboards

## What should we understand after D3?

By the end of this phase, we should be able to:

- Explain GitOps.
- Install and configure ArgoCD.
- Connect ArgoCD to a private GitHub repository.
- Deploy Helm charts through ArgoCD.
- Understand automated synchronization.
- Demonstrate self-healing.
- Understand pruning.
- Install Prometheus.
- Configure ServiceMonitors.
- Collect application metrics.
- Write basic PromQL queries.
- Build Grafana dashboards.
- Monitor application health, traffic, and CPU usage.

The most important practical outcome:

Change a configuration value in Git -> push -> ArgoCD detects it
-> Kubernetes updates automatically.

We also learn to observe what is happening inside the platform.

# ============================================================
# 02. UNDERSTANDING GITOPS
# ============================================================

## 2.1 What is GitOps?

GitOps is a deployment approach where Git acts as the source of truth
for infrastructure and application configuration.

Instead of manually deploying applications using Helm commands,
we store the desired configuration in a Git repository.

A GitOps controller, such as ArgoCD, continuously checks the repository
and makes the Kubernetes cluster match the configuration stored in Git.

In simple words:

Git describes what should be running.
ArgoCD makes Kubernetes match Git.

## 2.2 Before GitOps

Our earlier deployment workflow:

Developer
    |
    v
Helm upgrade
    |
    v
Kubernetes Cluster

For example:

helm upgrade cloudforge platform/charts/cloudforge \
  -n cloudforge-system

This approach works, but the developer must manually execute
deployment commands.

Problems:

- Deployment depends on the developer's machine.
- Someone must remember the correct command.
- Manual changes can create configuration drift.
- Deployment history is harder to connect to Git changes.
- Different developers may deploy differently.

## 2.3 After GitOps

Our new workflow:

Developer
    |
    v
Git commit
    |
    v
Git push
    |
    v
GitHub Repository
    |
    v
ArgoCD detects changes
    |
    v
Kubernetes Cluster updates

Now Git is the source of truth.

Instead of manually running Helm upgrades for CloudForge,
we update the configuration in Git.

ArgoCD detects the change and synchronizes Kubernetes.

## 2.4 Two reconciliation systems

There are two important reconciliation processes.

| Controller | Watches | Responsibility |
|---|---|---|
| Kubernetes controllers | Kubernetes API objects | Make actual resources match declared Kubernetes specifications |
| ArgoCD | Git repository | Make Kubernetes resources match the desired Git configuration |

Understand the difference:

Kubernetes controllers manage the state of resources inside Kubernetes.

ArgoCD manages the relationship between Git configuration
and Kubernetes resources.

Together:

Git commit
    |
    v
ArgoCD pulls configuration
    |
    v
Helm chart is rendered
    |
    v
Kubernetes manifests are applied
    |
    v
Kubernetes controllers run the workloads

## 2.5 Configuration drift

Configuration drift happens when the actual cluster state differs
from the desired configuration.

Example:

Git says:

replicas: 3

But someone manually changes Kubernetes:

kubectl scale deployment cloudforge-production-api \
  -n cloudforge-system --replicas=1

Now:

Desired state = 3 replicas
Actual state  = 1 replica

This is configuration drift.

With ArgoCD selfHeal enabled, ArgoCD detects the difference
and restores the desired state.

## 2.6 Prune and selfHeal

Two important ArgoCD settings:

prune: true

If a resource is removed from Git, ArgoCD can delete the corresponding
managed resource from Kubernetes during synchronization.

selfHeal: true

If someone manually changes a managed resource in Kubernetes,
ArgoCD can restore the Git-defined configuration.

Together, they help maintain Git as the source of truth.

Important:

Pruning can delete resources. Understand the consequences before
using it with databases, persistent volumes, or other stateful resources.

# ============================================================
# 03. UNDERSTANDING THE D3 ARCHITECTURE
# ============================================================

## Before D3

FastAPI + PostgreSQL
        |
        v
      Docker
        |
        v
   Kubernetes
        |
        v
      Helm

Helm was responsible for deploying our application.

## After D3

FastAPI + PostgreSQL
        |
        v
      Docker
        |
        v
   Kubernetes
        ^
        |
      ArgoCD
        ^
        |
      GitHub

Observability:

CloudForge API
        |
        | /metrics
        v
    Prometheus
        |
        | PromQL
        v
     Grafana

## Responsibilities

| Technology | Responsibility |
|---|---|
| Docker | Packages applications into containers |
| Kubernetes | Runs and manages containers |
| Helm | Packages Kubernetes deployment configuration |
| GitHub | Stores version-controlled configuration |
| ArgoCD | Synchronizes Git configuration with Kubernetes |
| Prometheus | Collects and stores time-series metrics |
| Grafana | Visualizes metrics through dashboards |

Important distinction:

Helm is still used.

We are not removing Helm from the architecture.

Instead, ArgoCD reads the Helm chart from Git, renders it,
and deploys the resulting Kubernetes resources.

# ============================================================
# 04. INSTALLING ARGOCD
# ============================================================

## 4.1 What is ArgoCD?

ArgoCD is a declarative GitOps continuous delivery tool for Kubernetes.

It runs inside Kubernetes and continuously monitors Git repositories.

When configuration changes, ArgoCD can synchronize the cluster.

## 4.2 Create the namespace

PowerShell:

kubectl create namespace argocd

Why?

We keep ArgoCD in its own namespace to separate its resources
from our application resources.

Our namespaces:

argocd
cloudforge-system
cf-sample-app
monitoring

## 4.3 Install ArgoCD

Run:

kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

This installs ArgoCD's Kubernetes resources.

## 4.4 Verify the installation

kubectl get pods -n argocd

Watch until the pods become ready:

kubectl get pods -n argocd -w

Also inspect deployments:

kubectl get deployments -n argocd

Check the Application CRD:

kubectl get crd applications.argoproj.io

A CRD is a Custom Resource Definition.

It extends Kubernetes by introducing additional resource types.

ArgoCD uses custom resources such as:

- Application
- AppProject
- ApplicationSet

# ============================================================
# 05. UNDERSTANDING ARGOCD COMPONENTS
# ============================================================

ArgoCD runs multiple components inside Kubernetes.

| Component | Responsibility |
|---|---|
| argocd-server | Provides the web interface and API |
| argocd-repo-server | Fetches Git repositories and renders Helm/Kustomize configuration |
| argocd-application-controller | Compares and synchronizes Applications |
| argocd-applicationset-controller | Manages ApplicationSet resources |
| argocd-redis | Provides caching |
| argocd-dex-server | Supports identity and SSO integrations |
| argocd-notifications-controller | Manages application notifications |

## Understand them simply

### argocd-server

The interface through which users interact with ArgoCD.

We use it through:

https://argocd.localhost

### argocd-repo-server

Connects to GitHub.

It fetches repository content and renders Helm charts.

If a private repository cannot be accessed, this component's logs
are an important place to investigate.

### argocd-application-controller

This is the main reconciliation controller.

It compares the desired state in Git with the actual state in Kubernetes.

It also performs synchronization.

### argocd-applicationset-controller

Manages ApplicationSet resources.

ApplicationSets help generate multiple Applications from templates
and repository or cluster information.

### argocd-redis

Provides caching for ArgoCD.

### argocd-dex-server

Supports identity integrations and single sign-on configurations.

### argocd-notifications-controller

Can send notifications about Application events and status changes.

# ============================================================
# 06. FIXING THE APPLICATIONSET CRD ISSUE
# ============================================================

## 6.1 The problem

During installation, we encountered an ApplicationSet controller issue.

An error similar to:

failed to get restmapping:
no matches for kind "ApplicationSet"
in version "argoproj.io/v1alpha1"

This means Kubernetes does not recognize the ApplicationSet resource.

The controller exists, but its required CRD is missing.

## 6.2 Understand the solution

Install the ApplicationSet CRD:

kubectl apply --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/crds/applicationset-crd.yaml

Why use --server-side?

Large CRDs can exceed the size limit for the kubectl client-side
last-applied-configuration annotation.

Server-side apply uses Kubernetes server-side field management
instead of relying on that annotation.

## 6.3 Verify CRDs

PowerShell:

kubectl get crd | findstr argoproj

Expected resource types include:

applications.argoproj.io
applicationsets.argoproj.io
appprojects.argoproj.io

The ApplicationSet CRD should now be present.

## 6.4 Restart the ApplicationSet controller pod

If the controller is still stuck, delete its pod:

kubectl delete pod -n argocd `
  -l app.kubernetes.io/name=argocd-applicationset-controller

Kubernetes should automatically recreate the pod because it is
managed by a controller.

Verify:

kubectl get pods -n argocd

Important:

Only restart it after addressing the missing CRD.

# ============================================================
# 07. ACCESSING THE ARGOCD DASHBOARD
# ============================================================

## 7.1 Retrieve the initial admin password

PowerShell:

kubectl -n argocd get secret argocd-initial-admin-secret `
  -o jsonpath="{.data.password}" |
  ForEach-Object {
    [System.Text.Encoding]::UTF8.GetString(
      [System.Convert]::FromBase64String($_)
    )
  }

Username:

admin

Save the password in a password manager.

Do not commit it to Git or expose it in screenshots.

## 7.2 Port-forwarding

Run:

kubectl port-forward -n argocd svc/argocd-server 8080:443

Keep the terminal open.

Visit:

https://localhost:8080

Port-forwarding creates a local connection to the Kubernetes Service.

It is useful for development and troubleshooting.

## 7.3 Expose the UI through Ingress

We also configured ArgoCD using Ingress.

Create:

platform/argocd/ingress.yaml

Content:

apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: argocd-server
  namespace: argocd
  annotations:
    nginx.ingress.kubernetes.io/backend-protocol: "HTTPS"
    nginx.ingress.kubernetes.io/ssl-redirect: "true"
spec:
  ingressClassName: nginx
  rules:
    - host: argocd.localhost
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: argocd-server
                port:
                  number: 443

Apply:

kubectl apply -f platform/argocd/ingress.yaml

Open:

https://argocd.localhost

A local certificate warning may appear in the browser.

## 7.4 Why did we initially configure this manually?

This is called the bootstrapping problem.

ArgoCD cannot manage its own initial Ingress before it has been installed.

Therefore, the first installation and access configuration
are performed manually.

We can keep the configuration in Git for reproducibility.

This is a common exception in GitOps bootstrapping.

# ============================================================
# 08. CONNECTING A PRIVATE GITHUB REPOSITORY
# ============================================================

## 8.1 Why does ArgoCD need repository credentials?

Our CloudForge GitHub repository is private.

Repository:

https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git

ArgoCD needs permission to read it.

It must be able to:

1. Authenticate with GitHub.
2. Fetch the repository.
3. Read the requested branch.
4. Locate the Helm chart.
5. Read the environment values file.
6. Render the Kubernetes resources.

## 8.2 The authentication error

We encountered:

authorization failed:
Write access to repository not granted

This indicated a repository authentication or authorization problem.

Possible causes include:

- Incorrect repository URL.
- Invalid token.
- Token without access to the repository.
- Incorrect token permissions.
- Expired or revoked token.
- Incorrect GitHub account or organization authorization.

Important clarification:

ArgoCD needs to read the repository. It does not normally need
write permission merely to deploy from Git.

Do not grant write access just to make a read-only deployment work.

## 8.3 Create a GitHub Personal Access Token

Navigate to:

GitHub
  -> Settings
  -> Developer settings
  -> Personal access tokens

For production-style use, prefer a fine-grained token with:

- Access restricted to the required repository.
- Contents: Read-only.
- Metadata: Read-only.

A classic token with the repo scope was used during our troubleshooting.

However, a classic token is broader than necessary in many cases.

Use the least privilege required.

## 8.4 Store repository credentials in Kubernetes

We use a Kubernetes Secret.

Secret name:

private-repo-creds

Namespace:

argocd

Important label:

argocd.argoproj.io/secret-type=repository

This label tells ArgoCD that the Secret contains repository credentials.

## 8.5 Create the Secret securely with PowerShell

Use:

$PAT = Read-Host -Prompt "Paste your new GitHub PAT" -AsSecureString

$PATPlain = [System.Net.NetworkCredential]::new("", $PAT).Password

$REPO = "https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git"

kubectl -n argocd delete secret private-repo-creds --ignore-not-found

kubectl -n argocd create secret generic private-repo-creds `
  --from-literal=type=git `
  --from-literal=url=$REPO `
  --from-literal=username=Aagaman-kc `
  --from-literal=password=$PATPlain `
  --dry-run=client -o yaml | kubectl apply -f -

kubectl -n argocd label secret private-repo-creds `
  argocd.argoproj.io/secret-type=repository --overwrite

Clear the temporary variables:

Remove-Variable PAT
Remove-Variable PATPlain

## 8.6 Understand what happened

1. PowerShell requested the token without displaying the input.
2. The token was temporarily converted to a string.
3. kubectl generated the Secret manifest in memory.
4. The manifest was piped to kubectl apply.
5. The Secret was stored in the argocd namespace.
6. The required ArgoCD label was attached.

Security note:

This avoids manually creating a token file or typing the token
directly into the command itself.

However, the plaintext token is temporarily present in process memory
and may be exposed through process arguments during execution.

For production, prefer an external secret-management solution
and controlled credential injection.

## 8.7 Verify the Secret without exposing credentials

Run:

kubectl get secret private-repo-creds -n argocd `
  -o jsonpath='{.metadata.labels}'

Expected:

{"argocd.argoproj.io/secret-type":"repository"}

Do not run this when sharing terminal output:

kubectl get secret private-repo-creds -n argocd -o yaml

Why?

Kubernetes Secret values are Base64-encoded.

Base64 is encoding, not encryption.

Anyone with the encoded value can decode it.

## 8.8 Important security warning

If a real token has been exposed in a terminal screenshot, shared
document, pasted text, or chat:

1. Revoke that token in GitHub.
2. Create a replacement token.
3. Give it only the required permissions.
4. Update the Kubernetes Secret.
5. Refresh the ArgoCD Application.

Never reuse a publicly exposed token.

# ============================================================
# 09. UNDERSTANDING THE GITOPS DIRECTORY STRUCTURE
# ============================================================

Our GitOps configuration is separated from the Helm charts.

Directory structure:

gitops/
|
+-- argocd/
|   |
|   +-- cloudforge-production.yaml
|   |
|   +-- sample-app-production.yaml
|
+-- envs/
    |
    +-- production/
        |
        +-- cloudforge-values.yaml
        |
        +-- sample-app-values.yaml

Our Helm charts remain in:

platform/charts/

Why separate these directories?

### platform/charts/

Contains reusable Helm charts.

These describe how applications should be deployed.

### gitops/argocd/

Contains ArgoCD Application resources.

These tell ArgoCD which repository, branch, chart, and destination
to use.

### gitops/envs/

Contains environment-specific configuration.

For example:

- Production replica count.
- Storage size.
- Resource requests.
- Ingress hostname.
- Image configuration.

This separation allows one Helm chart to be reused across
different environments.

# ============================================================
# 10. CREATING ENVIRONMENT VALUES FILES
# ============================================================

## 10.1 CloudForge production values

File:

gitops/envs/production/cloudforge-values.yaml

Content:

api:
  replicaCount: 2
  resources:
    requests:
      cpu: 100m
      memory: 128Mi

postgres:
  storage:
    size: 1Gi

ingress:
  host: cloudforge.localhost

Explanation:

api.replicaCount

Number of API replicas.

resources.requests

Minimum CPU and memory requested by the container.

postgres.storage.size

Persistent storage size requested by PostgreSQL.

ingress.host

Hostname used to access CloudForge through Ingress.

Important:

These values must match the actual values and structure expected
by our Helm chart.

## 10.2 Sample application production values

File:

gitops/envs/production/sample-app-values.yaml

Content:

app:
  name: sample-app

image:
  repository: sample-app
  tag: latest

ingress:
  host: sample-app.localhost

Explanation:

app.name

Application name.

image.repository

Container image repository.

image.tag

Image version or tag.

ingress.host

Hostname used to access the sample application.

# ============================================================
# 11. CREATING ARGOCD APPLICATIONS
# ============================================================

## 11.1 What is an ArgoCD Application?

An Application is a Kubernetes custom resource.

It tells ArgoCD:

- Which Git repository to read.
- Which branch to track.
- Which directory contains the Helm chart.
- Which values file to use.
- Which cluster to deploy to.
- Which namespace to use.
- How synchronization should work.

## 11.2 CloudForge production Application

File:

gitops/argocd/cloudforge-production.yaml

Content:

apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: cloudforge-production
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io

spec:
  project: default

  source:
    repoURL: https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git
    targetRevision: main
    path: platform/charts/cloudforge

    helm:
      valueFiles:
        - ../../../gitops/envs/production/cloudforge-values.yaml

  destination:
    server: https://kubernetes.default.svc
    namespace: cloudforge-system

  syncPolicy:
    automated:
      prune: true
      selfHeal: true

    syncOptions:
      - CreateNamespace=true

## 11.3 Understand the Application configuration

| Field | Explanation |
|---|---|
| apiVersion | ArgoCD Application API version |
| kind | Defines this resource as an Application |
| metadata.name | Application name |
| metadata.namespace | Namespace where the Application resource exists |
| finalizers | Controls cascading resource deletion |
| project | ArgoCD AppProject |
| repoURL | Git repository URL |
| targetRevision | Git branch, tag, or revision |
| path | Helm chart directory |
| valueFiles | Helm values overrides |
| destination.server | Kubernetes API destination |
| destination.namespace | Deployment namespace |
| prune | Deletes managed resources removed from Git |
| selfHeal | Reverts manual changes |
| CreateNamespace | Creates the destination namespace if needed |

## 11.4 Understand the destination server

This value:

https://kubernetes.default.svc

means the Kubernetes cluster where ArgoCD is running.

It is the internal Kubernetes API Service.

## 11.5 Understand the finalizer

This configuration:

finalizers:
  - resources-finalizer.argocd.argoproj.io

allows cascading deletion.

If the Application is deleted, ArgoCD can also delete the resources
managed by that Application.

Be careful.

Deleting an Application with this finalizer can remove its managed
resources.

Always understand the consequences before deleting an Application.

## 11.6 Sample application production Application

The sample Application follows the same pattern.

Important differences:

Application name:

sample-app-production

Chart path:

platform/charts/app-template

Values file:

../../../gitops/envs/production/sample-app-values.yaml

Destination namespace:

cf-sample-app

The Application points to its own chart and environment values.

Important:

Verify that these paths and chart names match the actual repository.

The chart must exist at the configured path.

The values file must be available relative to the chart source
as expected by ArgoCD's Helm source configuration.

# ============================================================
# 12. MOVING FROM HELM TO ARGOCD
# ============================================================

## 12.1 Why did we remove the previous Helm releases?

Previously, we deployed CloudForge and sample-app directly through Helm.

We now want ArgoCD to manage their desired state.

We removed the old releases:

helm uninstall cloudforge -n cloudforge-system

helm uninstall sample-app -n cf-sample-app

Why?

We want one deployment-management workflow rather than two
independent workflows managing the same resources.

Important:

This is a migration operation.

Inspect resource ownership and persistent storage before performing it.

Do not assume every resource is deleted or retained in exactly
the same way for every Helm chart.

## 12.2 Verify persistent storage

Check:

kubectl get pvc -n cloudforge-system

We observed an existing PVC:

data-cloudforge-postgres-0

Its status was Bound.

A PVC is a PersistentVolumeClaim.

It represents a request for persistent storage.

PostgreSQL uses persistent storage to retain database data.

Important:

PVC retention does not prove that the new ArgoCD-managed PostgreSQL
StatefulSet is mounting the old PVC.

Changing the Helm release name can change generated resource names.

For example:

Old PVC:

data-cloudforge-postgres-0

New release-generated PVC:

data-cloudforge-production-postgres-0

These may be different claims.

Before claiming that old database data is being reused, verify:

- The StatefulSet's volumeClaimTemplates.
- The PVC mounted by the PostgreSQL pod.
- The underlying PersistentVolume.
- The database contents.

Never delete a database PVC just to clean up old Helm resources.

## 12.3 Commit GitOps configuration

After creating the Application and values files:

git add gitops/

git commit -m "feat(gitops): add ArgoCD Applications"

git push origin main

Now the configuration exists in GitHub.

## 12.4 Apply the Applications

Run:

kubectl apply -f gitops/argocd/

This creates the ArgoCD Application custom resources.

## 12.5 Watch synchronization

kubectl get applications -n argocd -w

Possible progression:

OutOfSync + Missing
        |
        v
Synced + Progressing
        |
        v
Synced + Healthy

The exact timing depends on repository access, chart rendering,
resource creation, and pod readiness.

# ============================================================
# 13. UNDERSTANDING ARGOCD SYNCHRONIZATION
# ============================================================

There are two important status categories.

## 13.1 Sync status

Synced

Live Kubernetes resources match the desired Git configuration.

OutOfSync

The live cluster differs from the desired Git configuration.

Unknown

ArgoCD cannot currently determine the synchronization state.

Possible reasons include:

- Repository access problems.
- Chart rendering errors.
- Missing resources or CRDs.
- Comparison errors.

## 13.2 Health status

Healthy

The resources ArgoCD evaluates are healthy.

Progressing

Resources are still being created or becoming ready.

Degraded

One or more resources are unhealthy.

Missing

Expected resources are missing.

## 13.3 Synced and Healthy are different

An Application can be Healthy but OutOfSync.

Example:

A Deployment has healthy Pods, but its replica count differs
from the desired Git configuration.

The Pods may be healthy, but the cluster does not match Git.

For successful deployment verification, check both:

Synced + Healthy

## 13.4 Verify Application details

kubectl get applications -n argocd

Inspect a specific Application:

kubectl describe application cloudforge-production -n argocd

Inspect its events and conditions when something is wrong.

# ============================================================
# 14. THE GITOPS PRACTICAL DEMONSTRATION
# ============================================================

This is the most important practical demonstration of D3.

We will change the API replica count through Git.

## 14.1 Step 1 — Check current replicas

kubectl get pods -n cloudforge-system -l component=api

Our production values initially contain:

api:
  replicaCount: 2

We expect two API replicas.

## 14.2 Step 2 — Change the Git configuration

Open:

gitops/envs/production/cloudforge-values.yaml

Change:

api:
  replicaCount: 2

To:

api:
  replicaCount: 3

## 14.3 Step 3 — Commit and push

git add gitops/envs/production/cloudforge-values.yaml

git commit -m "scale(prod): api 2 to 3"

git push origin main

## 14.4 Step 4 — Watch ArgoCD

kubectl get applications -n argocd -w

Possible progression:

Synced + Healthy
        |
        v
OutOfSync + Healthy
        |
        v
Synced + Progressing
        |
        v
Synced + Healthy

Why?

1. GitHub receives the new commit.
2. ArgoCD detects the changed values file.
3. ArgoCD renders the Helm chart again.
4. ArgoCD compares the new desired state with Kubernetes.
5. ArgoCD synchronizes the change.
6. Kubernetes creates another API replica.

## 14.5 Step 5 — Verify the replicas

kubectl get pods -n cloudforge-system -l component=api

Expected:

Three API Pods.

The important lesson:

We did not need to run helm upgrade.

The Git push triggered the deployment process.

This is the core GitOps workflow.

# ============================================================
# 15. DEMONSTRATING SELF-HEALING
# ============================================================

Now we test what happens when somebody manually changes Kubernetes.

## 15.1 Break the desired state manually

Run:

kubectl scale deployment cloudforge-production-api `
  -n cloudforge-system --replicas=1

The actual state is now:

1 replica

But Git still says:

3 replicas

## 15.2 Watch the Pods

kubectl get pods -n cloudforge-system -l component=api -w

With selfHeal enabled, ArgoCD detects the difference.

The expected process:

1. Manual scaling changes the Deployment.
2. ArgoCD detects the drift.
3. ArgoCD compares the cluster with Git.
4. ArgoCD restores the desired replica count.
5. Kubernetes creates the missing Pods.

Expected final state:

3 API replicas.

Important:

The exact timing depends on the reconciliation and synchronization
configuration.

## 15.3 Why is this useful?

Without GitOps, manual changes can remain unnoticed.

With self-healing, accidental or unauthorized configuration changes
can be reverted to the declared state.

This makes deployments more predictable.

# ============================================================
# 16. INTRODUCTION TO OBSERVABILITY
# ============================================================

## 16.1 What is observability?

Observability is the ability to understand what is happening
inside a system by examining the information it produces.

For a platform, we need to understand:

- Is the application healthy?
- How many requests are arriving?
- Are requests failing?
- How much CPU is being used?
- How much memory is being consumed?
- Are Pods available?
- Is the database running?

Without observability, we may know that an application is broken
but not understand why.

## 16.2 Three common observability signals

Metrics

Numerical measurements collected over time.

Examples:

- Request count.
- Error rate.
- CPU usage.
- Memory usage.
- Request duration.

Logs

Records of events generated by applications and infrastructure.

Example:

2026-11-23 ERROR Database connection failed

Traces

Show how a request travels through multiple services.

Example:

Client -> API -> Authentication -> Database

In D3, we focus mainly on metrics.

## 16.3 Why Prometheus?

Prometheus collects and stores time-series metrics.

It can:

- Scrape application endpoints.
- Store numerical measurements over time.
- Query data using PromQL.
- Provide data to monitoring dashboards.
- Support alerting integrations.

Our FastAPI applications expose metrics through:

/metrics

Prometheus periodically requests this endpoint.

## 16.4 Why Grafana?

Grafana visualizes the metrics collected by Prometheus.

It provides:

- Time-series graphs.
- Stat panels.
- Tables.
- Dashboards.
- Monitoring views.

Simple distinction:

Prometheus collects and stores metrics.

Grafana visualizes metrics.

Grafana does not replace Prometheus.

# ============================================================
# 17. INSTALLING PROMETHEUS AND GRAFANA
# ============================================================

## 17.1 What is kube-prometheus-stack?

kube-prometheus-stack is a Helm chart that installs a monitoring stack.

It includes components such as:

- Prometheus.
- Grafana.
- Prometheus Operator.
- kube-state-metrics.
- Node Exporter.
- Alertmanager, when enabled.

It provides a convenient way to monitor Kubernetes.

## 17.2 Add the Helm repository

PowerShell:

helm repo add prometheus-community `
  https://prometheus-community.github.io/helm-charts

Update:

helm repo update

## 17.3 Create the values file

Create:

platform/prometheus/values.yaml

Content:

alertmanager:
  enabled: false

prometheus:
  prometheusSpec:
    retention: 1d

    resources:
      requests:
        memory: 256Mi
        cpu: 100m

      limits:
        memory: 512Mi

    scrapeInterval: 15s

  ingress:
    enabled: true
    ingressClassName: nginx
    hosts:
      - prometheus.localhost

grafana:
  resources:
    requests:
      memory: 128Mi
      cpu: 50m

    limits:
      memory: 512Mi

  ingress:
    enabled: true
    ingressClassName: nginx
    hosts:
      - grafana.localhost

  adminPassword: cloudforge-admin

kubeStateMetrics:
  enabled: true

nodeExporter:
  enabled: true

## 17.4 Understand the configuration

| Setting | Purpose |
|---|---|
| alertmanager.enabled: false | Disables Alertmanager to reduce local resource usage |
| retention: 1d | Keeps Prometheus data for one day |
| scrapeInterval: 15s | Scrapes metrics every 15 seconds |
| Grafana memory limit: 512Mi | Provides more memory for Grafana |
| Grafana adminPassword | Sets the local development admin password |
| kubeStateMetrics | Collects Kubernetes object-state metrics |
| nodeExporter | Exposes host and node metrics |

Why disable Alertmanager?

Our local kind cluster has limited resources.

Disabling Alertmanager reduces resource consumption.

We can add it back when we need alerting.

Why use one-day retention?

The local cluster has limited storage.

Keeping only one day of metrics reduces disk usage.

Why use a 15-second scrape interval?

It makes changes easier to observe during demonstrations.

Why give Grafana 512Mi?

The D3 setup observed Grafana running into memory pressure
with a lower limit.

512Mi is the configured development limit, not a universal
minimum for every Grafana installation.

## 17.5 Important security note

The configured password:

cloudforge-admin

is for local development only.

Do not use a hardcoded password in a production environment.

Use a Kubernetes Secret or an external secret manager,
and configure secure access.

## 17.6 Install the stack

Run:

helm upgrade --install kube-prometheus-stack `
  prometheus-community/kube-prometheus-stack `
  --namespace monitoring `
  --create-namespace `
  --values platform/prometheus/values.yaml `
  --timeout 10m

This command:

- Installs the chart if it does not exist.
- Upgrades it if it already exists.
- Creates the monitoring namespace.
- Applies our custom values.
- Allows up to ten minutes for the operation.

## 17.7 Verify the monitoring namespace

kubectl get pods -n monitoring

Wait until the components are ready.

Inspect:

kubectl get deployments -n monitoring

kubectl get services -n monitoring

kubectl get pvc -n monitoring

# ============================================================
# 18. UNDERSTANDING THE PROMETHEUS OPERATOR
# ============================================================

The Prometheus Operator manages Prometheus resources inside Kubernetes.

Instead of manually configuring every scrape target,
we can create Kubernetes custom resources.

One important custom resource is:

ServiceMonitor

It tells the Prometheus Operator which Kubernetes Services
should be scraped.

The operator then configures Prometheus accordingly.

This is a Kubernetes-native approach to monitoring configuration.

# ============================================================
# 19. UNDERSTANDING SERVICEMONITOR
# ============================================================

## 19.1 The problem

Prometheus is running, but it does not automatically know
that CloudForge exposes application metrics.

Our application exposes:

/metrics

However, Prometheus needs to know:

- Which Service to monitor.
- Which namespace contains that Service.
- Which labels identify the Service.
- Which port to scrape.
- Which metrics path to request.
- How frequently to scrape.

## 19.2 What is a ServiceMonitor?

A ServiceMonitor is a Prometheus Operator custom resource.

It tells Prometheus which Kubernetes Services to monitor.

A Service exposes Pods through a stable network endpoint.

A ServiceMonitor configures metric scraping.

These are different responsibilities.

Service:

Provides stable network access to Pods.

ServiceMonitor:

Tells Prometheus how to collect metrics from a Service.

## 19.3 Important labels

A ServiceMonitor selects Services using labels.

Example:

selector:
  matchLabels:
    app.kubernetes.io/name: cloudforge
    component: api

This means:

Find Services with both labels.

Important:

Do not blindly select using a release-specific instance label.

For example:

app.kubernetes.io/instance

may change when the Helm release name changes.

Prefer stable application labels when they are present.

# ============================================================
# 20. CONFIGURING CLOUDFORGE METRICS SCRAPING
# ============================================================

## 20.1 Create the ServiceMonitor

Create:

platform/prometheus/servicemonitor-cloudforge.yaml

Content:

apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor

metadata:
  name: cloudforge-api
  namespace: monitoring

  labels:
    release: kube-prometheus-stack

spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: cloudforge
      component: api

  namespaceSelector:
    matchNames:
      - cloudforge-system

  endpoints:
    - port: http
      path: /metrics
      interval: 15s

## 20.2 Understand the configuration

apiVersion

Identifies the Prometheus Operator API.

kind: ServiceMonitor

Defines a ServiceMonitor resource.

metadata.name

The name of our monitoring configuration.

metadata.namespace

The namespace containing the ServiceMonitor.

metadata.labels.release

The release label used by the Prometheus Operator's selector
configuration in our setup.

spec.selector

Selects Kubernetes Services using labels.

namespaceSelector

Tells the operator which namespace contains the target Services.

endpoints.port

The named Service port to scrape.

path

The metrics endpoint.

interval

How frequently Prometheus scrapes the target.

## 20.3 Why is the release label important?

Our ServiceMonitor includes:

release: kube-prometheus-stack

The installed Prometheus Operator configuration selects
ServiceMonitors using this release label.

Without a matching selector label, the ServiceMonitor may exist
but will not be selected by Prometheus.

Important:

The label must match the actual Prometheus Operator configuration.

It is not a universal hardcoded label required by every Prometheus
installation.

## 20.4 Why use the http port name?

The ServiceMonitor uses:

port: http

This refers to the Kubernetes Service port name.

It does not refer directly to a container port number.

The name must match the actual Service definition.

Inspect the Service:

kubectl get svc -n cloudforge-system

Inspect Service port names:

kubectl get svc -n cloudforge-system <SERVICE_NAME> `
  -o jsonpath='{.spec.ports[*].name}'

## 20.5 Apply the ServiceMonitor

kubectl apply -f platform/prometheus/servicemonitor-cloudforge.yaml

Wait for Prometheus to discover the target.

Open:

http://prometheus.localhost

Navigate to:

Status -> Targets

Look for:

serviceMonitor/monitoring/cloudforge-api/0

Expected when three API replicas are selected:

3 / 3 UP

This means all three targets are being scraped successfully.

The actual number depends on the number of matching endpoints.

# ============================================================
# 21. CONFIGURING SAMPLE-APP METRICS SCRAPING
# ============================================================

We also want Prometheus to scrape the sample application.

Create:

platform/prometheus/servicemonitor-sample-app.yaml

PowerShell:

@'
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor

metadata:
  name: sample-app
  namespace: monitoring

  labels:
    release: kube-prometheus-stack

spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: sample-app

  namespaceSelector:
    matchNames:
      - cf-sample-app

  endpoints:
    - port: http
      path: /metrics
      interval: 15s
'@ | Set-Content `
  -Path platform/prometheus/servicemonitor-sample-app.yaml `
  -Encoding utf8

Apply:

kubectl apply -f platform/prometheus/servicemonitor-sample-app.yaml

## 21.1 Why is the selector different?

CloudForge uses:

app.kubernetes.io/name: cloudforge
component: api

The sample application uses:

app.kubernetes.io/name: sample-app

The sample application's chart does not set the same component label.

Therefore, its selector is simpler.

## 21.2 Verify the target

Open:

http://prometheus.localhost

Navigate:

Status -> Targets

Look for the sample-app ServiceMonitor.

Expected in our original setup:

1 / 1 UP

If the target does not appear, check:

- ServiceMonitor labels.
- Prometheus Operator selectors.
- Service labels.
- Service port name.
- Target namespace.
- Application /metrics endpoint.

Do not restart the operator as the first troubleshooting step.

First inspect the selectors and labels.

If a restart is needed after a confirmed configuration problem,
identify the correct operator Deployment before restarting it.

# ============================================================
# 22. UNDERSTANDING PROMQL
# ============================================================

## 22.1 What is PromQL?

PromQL stands for Prometheus Query Language.

It is used to query and calculate information from Prometheus metrics.

We use PromQL to answer questions such as:

- How many requests are arriving?
- How frequently are errors occurring?
- How many API Pods are available?
- How much CPU are containers consuming?

## 22.2 Query a metric

Open:

http://prometheus.localhost

Go to the Graph page.

Enter:

cloudforge_health_checks_total

This queries the CloudForge health-check counter.

A counter is a metric that normally increases over time.

Its value depends on how many health checks have occurred.

## 22.3 Calculate the request or health-check rate

Query:

rate(cloudforge_health_checks_total[1m])

Explanation:

rate()

Calculates the per-second average increase of a counter.

[1m]

Uses the previous one minute of samples.

This helps us understand how frequently health checks are happening.

## 22.4 Why might the graph be flat?

If the application is receiving little traffic, the counter may not
increase noticeably.

Generate traffic:

1..20 | ForEach-Object {
    curl.exe -s http://cloudforge.localhost/health | Out-Null
}

Run the query again.

You should see activity if the metric is being incremented
by the health endpoint.

## 22.5 Important metric naming note

The exact metrics available depend on the instrumentation
implemented in the FastAPI application.

A metric name in a dashboard must actually exist in Prometheus.

Before writing dashboard queries, verify the metric in the
Prometheus expression browser.

# ============================================================
# 23. ACCESSING GRAFANA
# ============================================================

Open:

http://grafana.localhost

Development login:

Username:

admin

Password:

cloudforge-admin

Important:

This is the development password configured in our Helm values.

Do not reuse it in production.

## 23.1 Prometheus as a data source

The kube-prometheus-stack chart configures Prometheus as a Grafana
data source in the standard installation.

This means Grafana can query the metrics collected by Prometheus.

The relationship:

Application
    |
    v
Prometheus
    |
    v
Grafana

Prometheus stores the data.

Grafana queries Prometheus and visualizes the results.

# ============================================================
# 24. IMPORTING A KUBERNETES DASHBOARD
# ============================================================

Grafana provides community dashboards.

We can import an existing dashboard instead of creating
everything manually.

Steps:

1. Open Grafana.
2. Navigate to Dashboards.
3. Select New.
4. Select Import.
5. Enter dashboard ID:

315

6. Click Load.
7. Select Prometheus as the data source.
8. Click Import.

This imports a Kubernetes-oriented dashboard.

It can provide views of:

- CPU usage.
- Memory usage.
- Pod counts.
- Cluster resources.

Dashboard availability and compatibility can change.
If the imported dashboard is unavailable, use a compatible
community dashboard or build your own.

# ============================================================
# 25. BUILDING A CLOUDFORGE GRAFANA DASHBOARD
# ============================================================

We also create our own application-specific dashboard.

Dashboard name:

CloudForge Overview

## 25.1 Create the dashboard

In Grafana:

1. Open Dashboards.
2. Select New.
3. Select New Dashboard.
4. Add a visualization.
5. Choose Prometheus as the data source.
6. Enter the PromQL query.
7. Choose a visualization type.
8. Save the panel.

Repeat for each metric.

## 25.2 Panel 1 — CloudForge health checks per second

Query:

sum(rate(cloudforge_health_checks_total[1m]))

Visualization:

Time series

Explanation:

Shows the average number of health checks per second.

## 25.3 Panel 2 — Available CloudForge API replicas

Query:

kube_deployment_status_replicas_available{
  deployment="cloudforge-production-api",
  namespace="cloudforge-system"
}

Visualization:

Stat

Explanation:

Shows how many API replicas are currently available.

## 25.4 Panel 3 — PostgreSQL Pod running status

Query:

kube_pod_status_phase{
  namespace="cloudforge-system",
  pod=~"cloudforge-production-postgres-.*",
  phase="Running"
}

Visualization:

Stat

Explanation:

Shows the running-state metric for matching PostgreSQL Pods.

Note:

This query returns a series for each matching Pod.

For a single count of matching running Pods, use:

sum(
  kube_pod_status_phase{
    namespace="cloudforge-system",
    pod=~"cloudforge-production-postgres-.*",
    phase="Running"
  }
)

## 25.5 Panel 4 — Sample application requests per second

Query:

sum by (path) (
  rate(sample_app_requests_total[1m])
)

Visualization:

Time series

Explanation:

Shows the request rate grouped by the path label.

The metric and label must exist in the sample application's
instrumentation.

## 25.6 Panel 5 — API CPU usage

Query:

rate(
  container_cpu_usage_seconds_total{
    namespace="cloudforge-system",
    pod=~"cloudforge-production-api-.*",
    container="api"
  }[5m]
)

Visualization:

Time series

Explanation:

Shows the CPU usage rate for matching API containers.

The query depends on the metric labels exposed by the installed
Kubernetes monitoring stack.

## 25.7 Save the dashboard

Save the dashboard with the name:

CloudForge Overview

Our dashboard now gives us an application-focused view of the platform.

# ============================================================
# 26. GENERATING TRAFFIC FOR VISUALIZATION
# ============================================================

A dashboard may initially show no activity because there is not
enough traffic.

We can generate requests manually.

PowerShell:

1..100 | ForEach-Object {
    curl.exe -s http://cloudforge.localhost/health | Out-Null

    curl.exe -s http://sample-app.localhost/ | Out-Null

    Start-Sleep -Milliseconds 300
}

This sends requests to both applications.

Watch Grafana.

Expected behavior, depending on the instrumentation:

- Health-check rate increases.
- Sample application request rate increases.
- CPU usage may change.
- Request counters increase.

Important:

Metrics only appear when the application exposes them and Prometheus
successfully scrapes them.

# ============================================================
# 27. COMPLETE PROJECT FILE STRUCTURE
# ============================================================

Our important D3 files:

CloudForge/
|
+-- platform/
|   |
|   +-- argocd/
|   |   |
|   |   +-- ingress.yaml
|   |
|   +-- prometheus/
|   |   |
|   |   +-- values.yaml
|   |   |
|   |   +-- servicemonitor-cloudforge.yaml
|   |   |
|   |   +-- servicemonitor-sample-app.yaml
|   |
|   +-- charts/
|       |
|       +-- cloudforge/
|       |
|       +-- app-template/
|
+-- gitops/
    |
    +-- argocd/
    |   |
    |   +-- cloudforge-production.yaml
    |   |
    |   +-- sample-app-production.yaml
    |
    +-- envs/
        |
        +-- production/
            |
            +-- cloudforge-values.yaml
            |
            +-- sample-app-values.yaml

## File responsibilities

| File | Purpose |
|---|---|
| platform/argocd/ingress.yaml | Exposes the ArgoCD UI |
| platform/prometheus/values.yaml | Configures the monitoring stack |
| servicemonitor-cloudforge.yaml | Configures CloudForge scraping |
| servicemonitor-sample-app.yaml | Configures sample-app scraping |
| cloudforge-production.yaml | Defines CloudForge's ArgoCD Application |
| sample-app-production.yaml | Defines sample-app's ArgoCD Application |
| cloudforge-values.yaml | Production CloudForge configuration |
| sample-app-values.yaml | Production sample-app configuration |

# ============================================================
# 28. VERIFICATION RUNBOOK
# ============================================================

Use this runbook after installation and whenever you change
the D3 configuration.

## 28.1 Check the Kubernetes cluster

kubectl get nodes

The kind node should be Ready.

## 28.2 Check ArgoCD

kubectl get pods -n argocd

kubectl get applications -n argocd

Expected for successfully deployed Applications:

Synced + Healthy

## 28.3 Check CloudForge

kubectl get pods -n cloudforge-system

kubectl get deployments -n cloudforge-system

kubectl get pvc -n cloudforge-system

## 28.4 Check sample-app

kubectl get pods -n cf-sample-app

kubectl get deployments -n cf-sample-app

## 28.5 Check Prometheus and Grafana

kubectl get pods -n monitoring

kubectl get services -n monitoring

## 28.6 Test CloudForge health

curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/health

## 28.7 Test CloudForge readiness

curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/readyz

Expected example:

{"status":"ready","checks":{"database":"ok"}}

## 28.8 Test sample-app

curl.exe --resolve sample-app.localhost:80:127.0.0.1 `
  http://sample-app.localhost/

Expected example:

{"service":"sample-app","message":"hello from cloudforge"}

## 28.9 Verify Prometheus targets

Open:

http://prometheus.localhost

Navigate:

Status -> Targets

Check:

- cloudforge-api
- sample-app

Their targets should be UP.

## 28.10 Verify Grafana

Open:

http://grafana.localhost

Login with the configured development credentials.

Open:

CloudForge Overview

Check whether the panels display data.

# ============================================================
# 29. TROUBLESHOOTING GUIDE
# ============================================================

## 29.1 ARGOCD TROUBLESHOOTING

Problem:

Application shows Unknown.

Possible causes:

- Repository not accessible.
- ArgoCD has not completed comparison.
- Chart rendering error.
- Missing CRD.
- Incorrect source path.

Inspect:

kubectl describe application cloudforge-production -n argocd

Request hard refresh:

kubectl annotate application cloudforge-production `
  argocd.argoproj.io/refresh=hard `
  -n argocd --overwrite

## Problem: Private repository authorization failed

Possible causes:

- Invalid PAT.
- Insufficient token permissions.
- Incorrect repository URL.
- Token expired.
- Token does not have access to the repository.

Inspect the repository Secret label:

kubectl get secret private-repo-creds -n argocd `
  -o jsonpath='{.metadata.labels}'

Inspect repo-server logs:

kubectl logs -n argocd deployment/argocd-repo-server --tail=50

Do not print the Secret data.

## Problem: ApplicationSet controller CrashLoopBackOff

Possible cause:

Missing ApplicationSet CRD.

Apply:

kubectl apply --server-side -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/crds/applicationset-crd.yaml

Verify:

kubectl get crd applicationsets.argoproj.io

## Problem: Missing resources

Possible causes:

- Incorrect Helm chart path.
- Incorrect branch.
- Missing values file.
- Helm rendering error.

Inspect:

kubectl describe application cloudforge-production -n argocd

Check the source configuration in the Application YAML.

## 29.2 PROMETHEUS TROUBLESHOOTING

Problem:

No targets appear.

Possible causes:

- ServiceMonitor selector does not match Service labels.
- Namespace selector is incorrect.
- Prometheus is not selecting the ServiceMonitor.
- Service has no matching endpoints.

Inspect Services:

kubectl get svc -n cloudforge-system --show-labels

Inspect ServiceMonitor:

kubectl get servicemonitor -n monitoring --show-labels

Problem:

Target appears but is DOWN.

Possible causes:

- Incorrect Service port name.
- Application is not listening.
- Metrics endpoint is unavailable.
- Network or connection issue.

Inspect Service ports:

kubectl get svc -n cloudforge-system

Inspect Pod logs:

kubectl logs -n cloudforge-system <POD_NAME>

Test the application's metrics endpoint through an appropriate
local connection or port-forward.

Problem:

ServiceMonitor exists but is not discovered.

Possible causes:

- Missing release label.
- Prometheus selector mismatch.
- Incorrect namespace.

Inspect the ServiceMonitor:

kubectl describe servicemonitor cloudforge-api -n monitoring

Inspect the Prometheus resource:

kubectl get prometheus -n monitoring

Check its ServiceMonitor selector configuration.

## 29.3 GRAFANA TROUBLESHOOTING

Problem:

Grafana Pod is OOMKilled.

Possible cause:

Memory limit is too low for the current workload.

Inspect:

kubectl describe pod -n monitoring <GRAFANA_POD_NAME>

Review the Grafana resource configuration.

Our development configuration uses:

limits:
  memory: 512Mi

Problem:

Dashboard shows No data.

Possible causes:

- Prometheus is not scraping the target.
- Metric name is incorrect.
- Query labels do not match.
- Application is not generating traffic.
- Metric instrumentation does not expose the expected metric.

Check Prometheus Targets first.

Then execute the query directly in Prometheus.

Problem:

Grafana data source test fails.

Check:

Grafana
  -> Connections
  -> Data sources
  -> Prometheus
  -> Test

Verify the Prometheus Service and its internal URL.

# ============================================================
# 30. IMPORTANT GOTCHA — HELM RELEASE NAMING
# ============================================================

This was an important issue in our CloudForge setup.

Initially, the Helm release was named:

cloudforge

After moving to ArgoCD, the Application was named:

cloudforge-production

Our Helm chart generated resource names using the release name.

Therefore:

Old Deployment:

cloudforge-api

New Deployment:

cloudforge-production-api

This explains why the following command failed:

kubectl scale deployment cloudforge-api `
  -n cloudforge-system --replicas=1

The Deployment did not exist under that name.

## How should we avoid this?

Never assume that generated Kubernetes resource names remain
the same after changing a Helm release name.

Inspect the actual resources:

kubectl get deployments -n cloudforge-system

Inspect labels:

kubectl get deployments -n cloudforge-system --show-labels

Prefer stable labels for selecting resources.

Example:

app.kubernetes.io/name: cloudforge

component: api

A release-specific instance label can change when the release name changes.

This is especially important when configuring ServiceMonitors.

# ============================================================
# 31. IMPORTANT CONCEPTS AND TERMINOLOGY
# ============================================================

GitOps

A deployment approach where Git stores the desired configuration
and a controller reconciles the cluster to match it.

ArgoCD

A Kubernetes GitOps continuous delivery tool.

Application

An ArgoCD custom resource defining a Git source and deployment destination.

AppProject

A resource that provides logical grouping and access restrictions
for ArgoCD Applications.

CRD

Custom Resource Definition. Extends Kubernetes with additional resource types.

Reconciliation

The process of comparing actual state with desired state
and correcting differences.

Configuration drift

A difference between desired configuration and actual cluster state.

Sync

Applying the desired configuration from Git to Kubernetes.

Synced

The actual resources match the desired configuration.

OutOfSync

The actual resources differ from the desired configuration.

Self-heal

ArgoCD automatically corrects manual changes that conflict with Git.

Prune

ArgoCD removes managed resources that have been removed from Git.

Helm

A Kubernetes package manager that uses charts and values files.

Prometheus

A monitoring system that collects and stores time-series metrics.

PromQL

Prometheus Query Language.

Grafana

A visualization and dashboard platform.

Service

A Kubernetes resource that provides a stable network endpoint
for Pods.

ServiceMonitor

A Prometheus Operator custom resource that configures
which Services Prometheus should scrape.

Scraping

The process of periodically requesting metrics from an endpoint.

Metric

A numerical measurement collected over time.

Counter

A metric that generally increases over time.

Gauge

A metric that can increase or decrease.

Rate

A calculation of the per-second average increase of a counter.

Time series

A sequence of measurements associated with timestamps.

# ============================================================
# 32. INTERVIEW PREPARATION
# ============================================================

## Q1. What is GitOps?

Answer:

GitOps is a deployment model where Git acts as the single source
of truth for infrastructure and application configuration.

A controller such as ArgoCD continuously watches the repository
and reconciles Kubernetes so that the actual cluster matches
the desired configuration.

Every change becomes a Git commit.

This gives us version history, code review, auditability,
and a clear rollback mechanism through Git.

## Q2. What is the difference between prune and selfHeal?

Answer:

Prune deletes managed Kubernetes resources that have been removed
from the Git configuration.

SelfHeal detects manual changes in Kubernetes and restores
the desired configuration from Git.

Prune handles resources removed from Git.

SelfHeal handles manual changes that cause configuration drift.

## Q3. How do you connect ArgoCD to a private GitHub repository?

Answer:

ArgoCD needs authentication to fetch a private repository.

One approach is to store a GitHub Personal Access Token
inside a Kubernetes Secret.

The Secret is labeled:

argocd.argoproj.io/secret-type=repository

ArgoCD uses that Secret when accessing the repository.

Another approach is an SSH deploy key.

For production, I would prefer a repository-scoped read-only credential
and secure credential management.

## Q4. What is the difference between Helm and ArgoCD?

Answer:

Helm is a Kubernetes package manager.

It packages Kubernetes resources into reusable charts
and allows configuration through values files.

ArgoCD is a GitOps deployment controller.

It reads the desired configuration from Git and synchronizes
the Kubernetes cluster.

ArgoCD can use Helm charts as its deployment source.

They solve different problems and work together.

## Q5. What is the difference between Prometheus and Grafana?

Answer:

Prometheus collects, stores, and queries time-series metrics.

Grafana visualizes those metrics through dashboards.

Prometheus is the data collection and query layer.

Grafana is the visualization layer.

## Q6. Why do we use ServiceMonitor?

Answer:

A ServiceMonitor is a Prometheus Operator custom resource.

It tells Prometheus which Kubernetes Services to scrape.

It selects Services using labels, identifies the namespace,
specifies the named Service port, and defines the metrics path
and scrape interval.

A Service exposes Pods through a stable network endpoint.

A ServiceMonitor configures metrics collection from those Services.

## Q7. What is PromQL?

Answer:

PromQL is Prometheus Query Language.

It allows us to query and calculate information from time-series metrics.

For example:

rate(cloudforge_health_checks_total[1m])

This calculates the average per-second increase of the health-check
counter over the previous minute.

## Q8. What is a ServiceMonitor selector?

Answer:

The selector matches Kubernetes Services using labels.

For example:

matchLabels:
  app.kubernetes.io/name: cloudforge
  component: api

This selects Services that have both labels.

The namespace selector determines where those Services are located.

## Q9. What happens when you manually scale a Deployment
while ArgoCD selfHeal is enabled?

Answer:

ArgoCD detects that the live Deployment differs from the desired
Git configuration.

It then synchronizes the Deployment back to the Git-defined state.

This demonstrates configuration drift correction.

## Q10. Why should we avoid hardcoding passwords in Helm values?

Answer:

Helm values files are commonly committed to Git.

A hardcoded password can therefore become visible to anyone
who can access the repository.

Sensitive credentials should be stored using Kubernetes Secrets
or an external secret-management system.

# ============================================================
# 33. WHAT D3 UNLOCKS IN D4
# ============================================================

D4 introduces the SLO engine and release reliability decisions.

D3 provides the monitoring foundation needed by D4.

The D4 engine can query Prometheus to calculate service reliability.

## 33.1 What is an SLI?

SLI stands for Service Level Indicator.

It is a measurement of service reliability.

Examples:

- Successful request percentage.
- Error rate.
- Request latency.
- Availability.

## 33.2 What is an SLO?

SLO stands for Service Level Objective.

It is a target for an SLI.

Example:

99.9% of requests should succeed over a defined measurement window.

## 33.3 What is an error budget?

An error budget represents the amount of unreliability allowed
by the SLO.

For a 99.9% availability target:

Allowed failure percentage = 0.1%

The error budget is used to understand how much unreliability
the service can tolerate.

## 33.4 Important PromQL examples

Example 1 — Error ratio:

sum(rate(http_requests_total{status=~"5.."}[5m]))
/
sum(rate(http_requests_total[5m]))

This estimates the fraction of requests resulting in HTTP 5xx responses.

Example 2 — P95 latency:

histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket[5m])
  )
)

This estimates the 95th percentile request duration.

Example 3 — Request rate:

sum(rate(http_requests_total[5m]))

This calculates the total request rate.

Important:

These queries require the corresponding metrics and labels
to exist in the application's instrumentation.

Our actual metric names may differ.

## 33.5 How D4 uses D3

CloudForge application
        |
        v
Prometheus collects metrics
        |
        v
D4 FastAPI SLO engine
        |
        v
Prometheus queries
        |
        v
SLI and error-budget calculations
        |
        v
Release decision

Without Prometheus metrics, D4 does not have the necessary
measurement data.

D3 provides the data collection layer.

D4 builds reliability decisions on top of it.

# ============================================================
# 34. COMPLETE D3 ARCHITECTURE DIAGRAM
# ============================================================

                         DEVELOPER
                             |
                             |
                        git push
                             |
                             v
                   +-------------------+
                   |   GitHub Repo     |
                   |                   |
                   |  Helm Charts      |
                   |  GitOps Config    |
                   |  Values Files     |
                   +-------------------+
                             |
                             |
                     ArgoCD reads Git
                             |
                             v
                   +-------------------+
                   |      ArgoCD       |
                   |                   |
                   |  Repo Server      |
                   |  Application      |
                   |  Controller       |
                   |  API Server       |
                   +-------------------+
                             |
                             |
                      Helm Rendering
                             |
                             v
                   +-------------------+
                   |    Kubernetes     |
                   |                   |
                   | CloudForge API    |
                   | PostgreSQL        |
                   | Sample App        |
                   | Services          |
                   | Ingress           |
                   +-------------------+
                             |
                             |
                         /metrics
                             |
                             v
                   +-------------------+
                   |    Prometheus     |
                   |                   |
                   | Scraping          |
                   | Time-Series Data  |
                   | PromQL            |
                   +-------------------+
                             |
                             |
                        Data Queries
                             |
                             v
                   +-------------------+
                   |     Grafana       |
                   |                   |
                   | Dashboards        |
                   | CPU Usage          |
                   | Request Rate      |
                   | Application Stats |
                   +-------------------+

                     FUTURE: D4
                             |
                             v
                   +-------------------+
                   |   SLO Engine      |
                   |                   |
                   | SLI Calculation   |
                   | Error Budgets     |
                   | Burn Rate         |
                   | Release Gates     |
                   +-------------------+

# ============================================================
# 35. WHAT WE LEARNED IN D3
# ============================================================

| Skill | Practical knowledge gained |
|---|---|
| GitOps | Git becomes the source of truth |
| ArgoCD | Kubernetes deployments can be synchronized from Git |
| Private repository access | ArgoCD can authenticate to private GitHub repositories |
| Kubernetes Secrets | Repository credentials can be stored in Kubernetes |
| Application CRD | ArgoCD Applications connect Git to deployment destinations |
| Helm integration | ArgoCD can render Helm charts from Git |
| SelfHeal | Manual cluster drift can be corrected automatically |
| Prune | Resources removed from Git can be deleted |
| Prometheus | Application and Kubernetes metrics can be collected |
| ServiceMonitor | Prometheus scraping can be configured through Kubernetes resources |
| PromQL | Metrics can be queried and calculated |
| Grafana | Metrics can be visualized through dashboards |
| Troubleshooting | Repository, label, scraping, and dashboard issues can be diagnosed |

# ============================================================
# 36. FINAL D3 VERIFICATION CHECKLIST
# ============================================================

## GitOps and ArgoCD

[ ] Kubernetes cluster is running.

[ ] ArgoCD namespace exists.

[ ] ArgoCD Pods are ready.

[ ] Required ArgoCD CRDs are installed.

[ ] ArgoCD dashboard is accessible.

[ ] Private GitHub repository credentials are configured.

[ ] ArgoCD can access the repository.

[ ] CloudForge Application exists.

[ ] Sample application exists.

[ ] Both Applications are Synced.

[ ] Both Applications are Healthy.

[ ] Git changes can trigger deployments.

[ ] selfHeal has been tested.

## CloudForge

[ ] CloudForge API Pods are ready.

[ ] PostgreSQL Pod is ready.

[ ] Persistent storage has been inspected.

[ ] /health endpoint works.

[ ] /readyz endpoint works.

## Sample application

[ ] Sample application Pod is ready.

[ ] Sample application endpoint works.

## Prometheus

[ ] Monitoring namespace exists.

[ ] Prometheus Pods are ready.

[ ] Prometheus UI is accessible.

[ ] CloudForge ServiceMonitor exists.

[ ] Sample-app ServiceMonitor exists.

[ ] CloudForge targets are UP.

[ ] Sample-app targets are UP.

[ ] PromQL queries return data.

## Grafana

[ ] Grafana Pod is ready.

[ ] Grafana UI is accessible.

[ ] Prometheus data source is configured.

[ ] Kubernetes dashboard is imported or available.

[ ] CloudForge Overview dashboard is created.

[ ] Dashboard panels return data.

[ ] Traffic generation changes the graphs.

# ============================================================
# 37. FINAL MENTAL MODEL
# ============================================================

Remember the responsibility of each tool.

GitHub:

Stores the desired application and infrastructure configuration.

ArgoCD:

Reads Git and synchronizes Kubernetes with the desired state.

Helm:

Packages and renders reusable Kubernetes deployment configuration.

Kubernetes:

Runs and manages the actual application workloads.

Prometheus:

Collects and stores metrics over time.

Grafana:

Queries and visualizes those metrics.

The complete D3 workflow:

Developer
   |
   v
Git push
   |
   v
GitHub
   |
   v
ArgoCD
   |
   v
Helm rendering
   |
   v
Kubernetes
   |
   v
Applications
   |
   v
Prometheus
   |
   v
Grafana

The most important sentence to remember:

Git defines what should run, ArgoCD makes Kubernetes match Git,
Kubernetes runs the workloads, Prometheus measures them,
and Grafana makes those measurements understandable.

That is the foundation of our CloudForge GitOps and observability
platform.

# ============================================================
# END OF NOTE 5 — D3 COMPLETE
# NEXT: D4 — SLO ENGINE, ERROR BUDGETS & RELEASE RELIABILITY
# ============================================================