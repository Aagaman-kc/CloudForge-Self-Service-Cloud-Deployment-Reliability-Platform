# Note 3 — Kubernetes & CloudForge: Concise Learning Guide

> **Purpose**
>
> This is the shorter companion to `note3.md`.
> It preserves the important concepts, architecture, commands, and
> CloudForge context without repeating every explanation and troubleshooting
> detail from the full notes.
>
> **Learning objective:** Understand how Kubernetes takes a containerized
> FastAPI + PostgreSQL application and turns it into a manageable platform.
>
> **Environment**
> - OS: Windows
> - Shell: PowerShell
> - Project: `C:\projects\CloudForge`
> - Local cluster: kind
> - Cluster name: `cloudforge`
> - kubectl context: `kind-cloudforge`
> - Backend: FastAPI
> - Database: PostgreSQL
> - Package manager: Helm
> - Ingress controller: ingress-nginx

---

# PART 1 — LOCAL KUBERNETES ENVIRONMENT

## 1. What we are building

Previously, CloudForge ran containers using Docker and Docker Compose.

Now we are moving toward Kubernetes.

Docker Compose is useful for running a small group of containers.
Kubernetes provides orchestration: it manages application instances,
networking, storage, configuration, scaling, and recovery.

Our local architecture:

```text
                     Windows PC
                         |
             +-----------+-----------+
             |                       |
          kubectl                 Browser/curl
             |                       |
             v                       v
      Kubernetes API            localhost:80
          Server                     |
             |                       v
             |                Docker port mapping
             |                       |
             v                       v
      +--------------------------------------+
      |             Docker Desktop           |
      |                                      |
      |        kind Kubernetes node          |
      |                                      |
      |    +----------------------------+    |
      |    | Kubernetes control plane   |    |
      |    |                            |    |
      |    | ingress-nginx              |    |
      |    |                            |    |
      |    +----------------------------+    |
      +--------------------------------------+
```

### Understand the tools

| Tool | Responsibility |
|---|---|
| Docker Desktop | Runs the Docker engine |
| kind | Creates Kubernetes clusters using containers |
| kubectl | Communicates with the Kubernetes API |
| Helm | Packages and manages Kubernetes applications |
| Task | Runs project automation tasks |
| ingress-nginx | Implements HTTP/HTTPS Ingress routing |

**Important distinction:**

- Docker runs containers.
- kind runs Kubernetes nodes inside Docker containers.
- Kubernetes manages workloads running on those nodes.
- kubectl communicates with the Kubernetes API.
- Helm manages application resources through charts.
- An Ingress Controller implements Ingress routing rules.

## 2. Start Docker Desktop

kind depends on Docker because its Kubernetes nodes are Docker containers.

Start Docker Desktop and make sure the Linux container engine is running.

Check:

```powershell
docker version
docker info
```

If Docker commands fail, solve the Docker engine problem before
troubleshooting Kubernetes.

## 3. Install the Kubernetes tools

The tools used in this environment:

```powershell
winget install Kubernetes.kind
winget install Kubernetes.kubectl
winget install Helm.Helm
winget install Task.Task
```

Verify:

```powershell
kind version
kubectl version --client
helm version
task --version
```

## 4. Create the kind cluster

The project uses:

```text
kind/
  cluster.yaml
```

The configuration describes the local cluster and its node settings.

Create the cluster:

```powershell
kind create cluster --config .\kind\cluster.yaml
```

Check:

```powershell
kind get clusters
kubectl config get-contexts
kubectl config current-context
kubectl get nodes
```

Expected context:

```text
kind-cloudforge
```

Expected cluster name:

```text
cloudforge
```

### Why can a node initially show NotReady?

A new Kubernetes node needs time to initialize.

Kubernetes must bring up networking, system components, and node
services before the node becomes Ready.

Check:

```powershell
kubectl get nodes
kubectl get pods -A
```

`NotReady` immediately after creation can be temporary.
Investigate it if the node does not eventually become `Ready`.

## 5. Understand the control plane

The control plane manages the cluster.

| Component | Responsibility |
|---|---|
| kube-apiserver | Entry point for Kubernetes API requests |
| etcd | Stores cluster state |
| kube-scheduler | Chooses a node for unscheduled Pods |
| kube-controller-manager | Runs controllers that reconcile desired state |
| CoreDNS | Resolves Kubernetes Service DNS names |
| kubelet | Manages Pods on its node |

Simplified flow:

```text
kubectl command
      |
      v
kube-apiserver
      |
      v
etcd stores cluster state
      |
      v
Controllers observe desired state
      |
      v
Scheduler selects a node
      |
      v
kubelet starts the Pod
```

Kubernetes is not simply executing commands in order.
It continuously compares actual state with desired state and works
to make them match.

## 6. Install ingress-nginx

An Ingress resource describes HTTP/HTTPS routing rules.

An Ingress Controller implements those rules.

We use ingress-nginx.

The kind-specific configuration is important because it connects
traffic arriving at the Windows host to the Kubernetes node.

Conceptually:

```text
Browser / curl
      |
      v
Windows localhost:80
      |
      v
Docker port mapping
      |
      v
kind node port 80
      |
      v
ingress-nginx controller
      |
      v
Ingress routing rule
```

Check the controller:

```powershell
kubectl get pods -n ingress-nginx
kubectl get services -n ingress-nginx
kubectl get deployments -n ingress-nginx
```

Wait for readiness:

```powershell
kubectl wait `
  --namespace ingress-nginx `
  --for=condition=Ready pod `
  --selector=app.kubernetes.io/component=controller `
  --timeout=180s
```

### Why did localhost return NGINX 404?

A request to:

```powershell
curl.exe http://localhost/
```

returned an NGINX 404.

That was expected at this stage.

It meant:

1. The request reached the Ingress Controller.
2. NGINX received the HTTP request.
3. There was no matching application Ingress rule.
4. Therefore, NGINX had nowhere to route the request.

**A reachable Ingress Controller does not mean an application has
already been deployed.**

The application still needs a Deployment, Service, and Ingress rule.

### Admission webhook startup issue

During installation, an admission webhook Secret can temporarily
be unavailable while its certificate-generation Jobs are running.

Inspect:

```powershell
kubectl get jobs -n ingress-nginx
kubectl get secrets -n ingress-nginx
kubectl get pods -n ingress-nginx
kubectl describe pod -n ingress-nginx <pod-name>
```

A temporary `FailedMount` does not automatically mean the installation
is permanently broken. Check whether the Secret appears and the
controller becomes Ready.

---

# PART 2 — KUBERNETES FUNDAMENTALS

## 7. The most important mental model: desired state

Kubernetes is declarative.

Instead of manually telling Kubernetes how to start every container,
we describe the state we want.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cloudforge-api
spec:
  replicas: 2
```

This describes the desired state:

> I want a Deployment named cloudforge-api that maintains two replicas.

Kubernetes controllers continuously reconcile actual state with
the desired state.

```text
        Desired state
       "2 API replicas"
              |
              v
      Kubernetes API
              |
              v
        Controllers
              |
              v
       Actual cluster state
              |
              |
       Only 1 Pod running?
              |
              v
      Controller creates
         another Pod
```

This is called the **reconciliation loop**.

It is one of the most important ideas in Kubernetes.

## 8. Namespace

A Namespace logically separates resources inside a cluster.

Example:

```text
Kubernetes cluster
|
+-- kube-system
|     Core Kubernetes components
|
+-- ingress-nginx
|     Ingress Controller
|
+-- cloudforge-system
|     CloudForge API and PostgreSQL
|
+-- cf-sample-app
      Example tenant application
```

Useful commands:

```powershell
kubectl get namespaces
kubectl get pods -A
kubectl get all -n cloudforge-system
kubectl get all -n cf-sample-app
```

Create a namespace:

```powershell
kubectl create namespace cloudforge-system
```

### Important

A Namespace provides logical separation, naming scope, and a place
to apply policies.

A Namespace alone is **not a complete security boundary**.
RBAC and NetworkPolicy provide additional access controls.

A Service can be referenced by its short name inside its own
namespace. From another namespace, use:

```text
service-name.namespace-name
```

For example:

```text
cloudforge-postgres.cloudforge-system
```

## 9. Pod

A Pod is the smallest deployable Kubernetes unit.

A Pod contains one or more containers that share:

- Network namespace and Pod IP.
- Port space.
- Volumes attached to the Pod.
- A lifecycle.

Example:

```text
Pod: cloudforge-api-xxxxx
|
+-- FastAPI container
|
+-- Shared Pod network
|
+-- Mounted volumes, if configured
```

Most application Pods contain one main application container.

A Pod is not a permanent server.
It can be deleted, recreated, rescheduled, or replaced.

Therefore:

**Do not depend on a Pod IP or a generated Pod name as a permanent
application address.**

Use a Service for stable network access.

Inspect Pods:

```powershell
kubectl get pods -n cloudforge-system
kubectl describe pod <pod-name> -n cloudforge-system
kubectl logs <pod-name> -n cloudforge-system
```

## 10. Labels and selectors

Labels are key-value metadata attached to Kubernetes objects.

Example:

```yaml
labels:
  app.kubernetes.io/name: cloudforge
  component: api
```

A selector finds resources matching labels.

Example:

```yaml
selector:
  component: api
```

This is how a Service or Deployment identifies the Pods it manages
or routes traffic to.

```text
Pod A: component=api
Pod B: component=api
Pod C: component=postgres

Selector: component=api
             |
             +---- Pod A
             |
             +---- Pod B
```

Inspect labels:

```powershell
kubectl get pods -n cloudforge-system --show-labels
kubectl get pods -n cloudforge-system -l component=api
```

**Remember:** Kubernetes does not select Pods by their generated
names. It uses selectors and labels.

## 11. ReplicaSet and Deployment

These three concepts are connected:

```text
Deployment
    |
    v
ReplicaSet
    |
    +------ Pod
    |
    +------ Pod
    |
    +------ Pod
```

### Deployment

A Deployment manages application rollout and desired replica count.

Example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cloudforge-api
spec:
  replicas: 2
  selector:
    matchLabels:
      component: api
  template:
    metadata:
      labels:
        component: api
    spec:
      containers:
        - name: api
          image: cloudforge-api:latest
          ports:
            - containerPort: 8000
```

### ReplicaSet

A ReplicaSet ensures that the required number of matching Pods exists.

If a Pod disappears, the ReplicaSet works to create another.

### Deployment versus ReplicaSet

- Deployment manages application updates and rollout history.
- ReplicaSet maintains the requested number of Pods.
- Pods run the actual containers.

Usually, create Deployments rather than managing ReplicaSets
directly.

### Useful commands

```powershell
kubectl get deployments -n cloudforge-system
kubectl get replicasets -n cloudforge-system
kubectl get pods -n cloudforge-system

kubectl scale deployment cloudforge-api `
  --replicas=3 `
  -n cloudforge-system

kubectl rollout status deployment/cloudforge-api -n cloudforge-system
kubectl rollout history deployment/cloudforge-api -n cloudforge-system
kubectl rollout undo deployment/cloudforge-api -n cloudforge-system
```

A Deployment's selector is effectively immutable after creation.
Choose its labels carefully.

## 12. StatefulSet

A StatefulSet manages workloads that need stable identity and
persistent storage association.

Typical examples:

- PostgreSQL
- MySQL
- MongoDB
- Other stateful systems

A Deployment creates replaceable Pods whose generated names can change.

A StatefulSet creates Pods with stable ordinal identities:

```text
postgres-0
postgres-1
postgres-2
```

Each ordinal can have an associated PersistentVolumeClaim.

```text
StatefulSet: postgres
       |
       +---- postgres-0
       |        |
       |        +---- PVC for postgres-0
       |
       +---- postgres-1
                |
                +---- PVC for postgres-1
```

For CloudForge, PostgreSQL is represented by a StatefulSet.

### Important distinctions

- A StatefulSet provides stable identity and storage association.
- It does not automatically make PostgreSQL highly available.
- A single replica means one PostgreSQL instance.
- Database replication, failover, backups, and recovery require
  additional design.

A StatefulSet's stable per-Pod network identity normally uses a
governing headless Service (`clusterIP: None`).

A regular ClusterIP Service can still provide a stable connection
endpoint for an application connecting to PostgreSQL.

## 13. Service

A Pod's IP is not a reliable permanent address.

A Service provides a stable network endpoint for a group of Pods.

Example:

```text
          cloudforge-api Service
                  |
                  v
          Selector: component=api
                  |
          +-------+-------+
          |               |
          v               v
      API Pod 1        API Pod 2
```

Example manifest:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: cloudforge-api
spec:
  type: ClusterIP
  selector:
    component: api
  ports:
    - port: 8000
      targetPort: 8000
```

### Service types

| Type | Purpose |
|---|---|
| ClusterIP | Internal cluster access |
| NodePort | Exposes a port on cluster nodes |
| LoadBalancer | Requests an external load balancer |
| ExternalName | Maps a Service name to an external DNS name |

For CloudForge:

- API Service: ClusterIP.
- PostgreSQL Service: ClusterIP.
- Ingress routes external HTTP traffic to the API Service.

### Service port versus targetPort

```yaml
ports:
  - port: 8000
    targetPort: 8000
```

- `port`: the port exposed by the Service.
- `targetPort`: the destination port on the selected Pod.

### EndpointSlices

A Service uses selectors to identify matching Pods.
Kubernetes represents the selected network endpoints through
EndpointSlices.

Inspect:

```powershell
kubectl get services -n cloudforge-system
kubectl get endpointslices -n cloudforge-system
```

If a Service has no usable endpoints, check:

1. Does the Service selector match Pod labels?
2. Are the Pods running?
3. Are the Pods Ready?
4. Are the ports correct?

## 14. Ingress

Ingress provides HTTP/HTTPS routing to Services.

Example:

```text
Browser
   |
   v
cloudforge.localhost
   |
   v
Ingress Controller
   |
   v
Ingress rule
   |
   v
cloudforge-api Service
   |
   v
FastAPI Pod
```

Example:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: cloudforge
spec:
  ingressClassName: nginx
  rules:
    - host: cloudforge.localhost
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: cloudforge-api
                port:
                  number: 8000
```

### Ingress versus Ingress Controller

| Ingress | Ingress Controller |
|---|---|
| Describes routing rules | Implements routing rules |
| Kubernetes resource | Running controller workload |
| Says which host/path maps to which Service | Receives traffic and forwards it |

Creating an Ingress without a functioning controller does not
automatically expose the application.

The exact external traffic path depends on the kind port mapping
and ingress-nginx deployment configuration.

---

# PART 3 — CONFIGURATION, SECURITY, AND STORAGE

## 15. ConfigMap

A ConfigMap stores non-sensitive configuration.

Examples:

- Application mode.
- Log level.
- Feature flags.
- Non-secret environment settings.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cloudforge-config
data:
  APP_ENV: development
  LOG_LEVEL: info
```

A Pod can consume ConfigMap values as environment variables
or mounted files.

Use ConfigMaps for configuration, not passwords.

## 16. Secret

A Secret stores sensitive configuration such as:

- Database passwords.
- API tokens.
- Credentials.

Example:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: cloudforge-postgres
type: Opaque
stringData:
  POSTGRES_USER: cloudforge
  POSTGRES_PASSWORD: change-me
  POSTGRES_DB: cloudforge
```

### Important security distinction

- `data` expects Base64-encoded values.
- `stringData` accepts ordinary strings and is converted by Kubernetes.
- Base64 is encoding, not encryption.
- Kubernetes Secrets are not automatically encrypted at rest in every
  cluster configuration.
- Access should be restricted with RBAC.
- Production systems should use an appropriate secret-management
  strategy and encryption-at-rest configuration.

Do not commit real production credentials to Git.

## 17. ServiceAccount and RBAC

A ServiceAccount gives a workload an identity inside Kubernetes.

```text
Pod
 |
 v
ServiceAccount
 |
 v
RBAC authorization
 |
 +---- Role
 |
 +---- RoleBinding
```

Important:

A ServiceAccount alone does not grant permissions.

RBAC determines what the identity can do.

| Object | Purpose |
|---|---|
| ServiceAccount | Workload identity |
| Role | Permissions within a namespace |
| ClusterRole | Cluster-wide or reusable permissions |
| RoleBinding | Grants a Role or ClusterRole to identities |
| ClusterRoleBinding | Grants cluster-level permissions |

For workloads that do not need to call the Kubernetes API,
consider disabling automatic token mounting:

```yaml
automountServiceAccountToken: false
```

IRSA is an AWS EKS-specific approach for associating Kubernetes
workload identity with AWS IAM permissions.

## 18. Resource requests and limits

Kubernetes uses resource requests and limits to manage CPU
and memory.

Example:

```yaml
resources:
  requests:
    cpu: "100m"
    memory: "128Mi"
  limits:
    cpu: "500m"
    memory: "512Mi"
```

### Requests

The amount of resource Kubernetes uses when making scheduling
decisions.

### Limits

The maximum resource amount allowed for the container.

Typical behavior:

- CPU limits can throttle CPU usage.
- Memory limits can result in an OOM kill when exceeded.

## 19. ResourceQuota and LimitRange

These objects help control resource consumption inside a Namespace.

### ResourceQuota

Limits aggregate resource consumption for a Namespace.

Example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: tenant-quota
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
    pods: "10"
```

Think:

> How much total resource consumption can this Namespace use?

### LimitRange

Defines defaults and minimum/maximum resource values for individual
containers or Pods.

Think:

> What resource settings should an individual workload receive?

| ResourceQuota | LimitRange |
|---|---|
| Namespace-wide aggregate limit | Per-container or per-Pod constraints |
| Controls total consumption | Controls individual resource settings |
| Example: total memory requests | Example: default memory request |

If a quota requires resource requests or limits, workloads may need
to specify them or receive defaults through a LimitRange.

## 20. NetworkPolicy

NetworkPolicy controls which network connections are allowed
to or from selected Pods.

Example use cases:

- Only the API can connect to PostgreSQL.
- Only the Ingress Controller can reach the API.
- Tenant workloads should not freely communicate with each other.

Conceptually:

```text
Ingress Controller
        |
        v
    API Pod
        |
        v
 PostgreSQL Pod
```

A NetworkPolicy can restrict unwanted traffic between these components.

**Important:** NetworkPolicy enforcement depends on the cluster's
network plugin (CNI).

kind's default kindnet does not enforce NetworkPolicy.
Do not rely on a policy for actual isolation until a compatible
CNI implementation is installed and verified.

In the sample-app chart, NetworkPolicy is defined but disabled
when `networkPolicy.enabled: false`.

---

# PART 4 — PERSISTENT STORAGE AND HEALTH

## 21. PV, PVC, and StorageClass

Containers are replaceable. Their writable container filesystem
is not a reliable place for important database data.

Kubernetes persistent storage separates data from the container
lifecycle.

### PersistentVolume (PV)

Represents provisioned storage.

### PersistentVolumeClaim (PVC)

A workload's request for persistent storage.

### StorageClass

Defines how storage can be dynamically provisioned.

Relationship:

```text
PostgreSQL StatefulSet
          |
          v
PersistentVolumeClaim
          |
          v
StorageClass
          |
          v
PersistentVolume
          |
          v
Persistent storage
```

For a StatefulSet, PVCs can be created from `volumeClaimTemplates`.

A typical PostgreSQL PVC name is:

```text
data-cloudforge-postgres-0
```

### Important storage details

- PVC is a request for storage, not the storage itself.
- PV represents the provisioned storage.
- StorageClass defines provisioning behavior.
- `ReadWriteOnce` means read-write mounting by one node, not
  necessarily one Pod.
- PVC retention and deletion behavior depends on the relevant
  StatefulSet PVC retention policy and PV reclaim policy.

Inspect:

```powershell
kubectl get pvc -n cloudforge-system
kubectl get pv
kubectl get storageclass
```

If a PVC stays Pending, investigate its StorageClass, provisioner,
capacity request, and events.

## 22. Liveness, readiness, and startup probes

Probes tell Kubernetes about the health and availability of a container.

| Probe | Question | Failure behavior |
|---|---|---|
| Liveness | Should this container be restarted? | Container is restarted |
| Readiness | Should this Pod receive Service traffic? | Pod is removed from ready endpoints |
| Startup | Has the application finished starting? | Startup is retried; startup probe gates other probes |

### CloudForge example

FastAPI endpoints:

```text
/health
/readyz
```

A good separation:

- `/health`: checks whether the API process is alive.
- `/readyz`: checks whether the application is ready to serve traffic,
  including its database dependency.

For PostgreSQL, `pg_isready` can be used for health checks.

**Why separate liveness and readiness?**

If PostgreSQL temporarily becomes unavailable, the API might still
be running correctly as a process.

Restarting the API repeatedly may not solve a database problem.
Readiness can stop sending traffic to the API while liveness avoids
unnecessary restarts.

---

# PART 5 — CLOUD FORGE ARCHITECTURE

## 23. How the CloudForge components fit together

CloudForge uses FastAPI as its backend and PostgreSQL as its database.

The Kubernetes architecture:

```text
                    Browser / curl
                          |
                          v
                 cloudforge.localhost
                          |
                          v
                 ingress-nginx
                          |
                          v
                    Ingress rule
                          |
                          v
                 cloudforge-api Service
                          |
                          v
                   FastAPI Pod
                          |
                          v
                 PostgreSQL Service
                          |
                          v
                PostgreSQL StatefulSet
                          |
                          v
                       PVC/PV
```

### Responsibilities

| Component | Responsibility |
|---|---|
| Ingress Controller | Receives external HTTP traffic |
| Ingress | Routes host/path to API Service |
| API Service | Stable internal endpoint for FastAPI |
| API Deployment | Maintains FastAPI Pods |
| PostgreSQL Service | Stable internal database endpoint |
| PostgreSQL StatefulSet | Manages PostgreSQL Pod identity |
| PVC/PV | Persists PostgreSQL data |
| Secret | Holds database credentials |
| ServiceAccount | Gives workload identity |
| ConfigMap | Holds non-sensitive configuration |

## 24. CloudForge namespaces

The intended logical organization:

```text
Kubernetes cluster
|
+-- cloudforge-system
|     |
|     +-- cloudforge-api Deployment
|     +-- cloudforge-api Service
|     +-- cloudforge-postgres StatefulSet
|     +-- cloudforge-postgres Service
|     +-- PostgreSQL Secret
|     +-- ServiceAccount
|     +-- Ingress
|     +-- PVC
|
+-- cf-sample-app
|     |
|     +-- Sample application resources
|     +-- Service
|     +-- Ingress
|     +-- ServiceAccount
|     +-- ResourceQuota
|     +-- LimitRange
|     +-- NetworkPolicy (disabled in values)
|
+-- ingress-nginx
|     |
|     +-- Ingress Controller
|
+-- kube-system
      |
      +-- Core Kubernetes components
```

This is the intended organization; use `kubectl get all -A`,
`kubectl get pvc -A`, and `kubectl get ingress -A` to confirm
the current live cluster state.

## 25. CloudForge Helm chart structure

The main chart is:

```text
platform/
  charts/
    cloudforge/
      Chart.yaml
      values.yaml
      .helmignore
      templates/
        _helpers.tpl
        serviceaccount.yaml
        postgres-secret.yaml
        postgres-service.yaml
        postgres-statefulset.yaml
        api-deployment.yaml
        api-service.yaml
        ingress.yaml

    app-template/
      Chart.yaml
      values.yaml
      templates/
        ...
```

### What each file does

| File | Purpose |
|---|---|
| Chart.yaml | Chart metadata |
| values.yaml | Configurable defaults |
| .helmignore | Excludes files from chart packaging |
| _helpers.tpl | Reusable template helpers |
| serviceaccount.yaml | Workload identity |
| postgres-secret.yaml | Database credentials |
| postgres-service.yaml | Database network endpoint |
| postgres-statefulset.yaml | PostgreSQL workload and storage |
| api-deployment.yaml | FastAPI workload |
| api-service.yaml | FastAPI network endpoint |
| ingress.yaml | External HTTP routing |

**Important:** `_helpers.tpl` belongs inside the chart's `templates`
directory. Helpers are scoped to their chart; one chart does not
automatically share its helpers with another chart.

## 26. Helm: how it works

Helm is a Kubernetes package manager.

A chart contains templates and configurable values.

```text
Chart.yaml
values.yaml
templates/
    |
    v
Helm renders templates
    |
    v
Kubernetes resource manifests
    |
    v
Kubernetes API
    |
    v
Controllers reconcile resources
```

Helm does not replace Kubernetes.
It helps package, configure, install, and upgrade Kubernetes resources.

### Validate and render

Run from:

```text
C:\projects\CloudForge
```

Commands:

```powershell
helm lint .\platform\charts\cloudforge

helm template cloudforge `
  .\platform\charts\cloudforge `
  --namespace cloudforge-system

helm template cloudforge `
  .\platform\charts\cloudforge `
  --namespace cloudforge-system `
  --show-only templates/api-deployment.yaml
```

### Install or upgrade

```powershell
helm upgrade --install cloudforge `
  .\platform\charts\cloudforge `
  --namespace cloudforge-system `
  --create-namespace
```

Inspect:

```powershell
helm list -n cloudforge-system
helm status cloudforge -n cloudforge-system
helm get values cloudforge -n cloudforge-system
helm get manifest cloudforge -n cloudforge-system
```

`upgrade --install` installs a release if it does not exist and
upgrades it if it already exists.

A Helm release is not a Pod or Service. It is Helm's managed
installation record for the resources rendered from the chart.

## 27. CloudForge image workflow

Build the FastAPI image:

```powershell
docker build -t cloudforge-api:latest ./backend
```

Load it into kind:

```powershell
kind load docker-image cloudforge-api:latest --name cloudforge
```

Check that the image is available in the kind node:

```powershell
docker exec cloudforge-control-plane crictl images |
  findstr cloudforge-api
```

Why load the image?

The kind node runs inside a container. An image built in the host
Docker environment is not automatically guaranteed to be available
to the Kubernetes node in every setup.

If the image is missing, a Pod may encounter `ImagePullBackOff`
or `ErrImageNeverPull`, depending on its image pull policy.

## 28. Database connection

The CloudForge chart helper generates a connection URL in this form:

```text
postgresql+psycopg://cloudforge:cloudforge@cloudforge-postgres:5432/cloudforge
```

Breakdown:

| Part | Meaning |
|---|---|
| postgresql+psycopg | SQLAlchemy dialect and driver |
| cloudforge | Database username |
| cloudforge | Example development password |
| cloudforge-postgres | Kubernetes Service DNS name |
| 5432 | PostgreSQL Service port |
| cloudforge | Database name |

The FastAPI Pod connects to the PostgreSQL Service, not directly
to a Pod IP.

This is important because the PostgreSQL Pod can be replaced while
the Service continues to provide a stable network endpoint.

The example credentials are for local development only.
Do not use them as production credentials.

## 29. Verify CloudForge

Check resources:

```powershell
kubectl get all -n cloudforge-system
kubectl get ingress -n cloudforge-system
kubectl get pvc -n cloudforge-system
kubectl get secrets -n cloudforge-system
```

Check logs:

```powershell
kubectl logs deployment/cloudforge-api -n cloudforge-system
kubectl logs statefulset/cloudforge-postgres -n cloudforge-system
```

Check the API:

```powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/health
```

Expected response:

```json
{
  "status": "healthy",
  "service": "cloudforge",
  "version": "1.0.0"
}
```

Check readiness:

```powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/readyz
```

Expected response:

```json
{
  "status": "ready",
  "checks": {
    "database": "ok"
  }
}
```

Check Swagger:

```powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/docs
```

### What does database: ok prove?

It indicates that the API successfully reached PostgreSQL and
completed its database readiness check, such as `SELECT 1`.

It is stronger evidence than simply seeing the API Pod in Running
state.

---

# PART 6 — COMPLETE REQUEST FLOW

## 30. Follow one request from Windows to PostgreSQL

Suppose we request:

```text
http://cloudforge.localhost/readyz
```

The request travels through the system:

```text
1. Windows curl
       |
       v
2. Host resolves cloudforge.localhost
   to 127.0.0.1 using --resolve
       |
       v
3. Docker port mapping
   host port 80 -> kind node port 80
       |
       v
4. ingress-nginx controller
       |
       v
5. Ingress matches:
   Host = cloudforge.localhost
   Path = /readyz
       |
       v
6. cloudforge-api Service
       |
       v
7. Service EndpointSlice
       |
       v
8. Ready FastAPI Pod
       |
       v
9. FastAPI executes /readyz
       |
       v
10. API resolves cloudforge-postgres
        through Kubernetes DNS
       |
       v
11. PostgreSQL Service
       |
       v
12. PostgreSQL Pod
       |
       v
13. Database health query
       |
       v
14. Response returns to curl
```

This is the complete connection between:

- External networking.
- Ingress.
- Service discovery.
- Pod selection.
- Application execution.
- Database connectivity.
- Persistent storage.

If any layer fails, troubleshoot that layer instead of assuming
the entire cluster is broken.

---

# PART 7 — TROUBLESHOOTING QUICK REFERENCE

## 31. Common symptoms

| Symptom | Likely area to inspect |
|---|---|
| Docker command fails | Docker Desktop engine |
| Node NotReady | Node initialization, networking, kubelet |
| Pod Pending | Scheduling, resources, PVC |
| ImagePullBackOff | Image name, registry, image availability |
| CrashLoopBackOff | Application startup, configuration, logs |
| ContainerCreating | Image pull, volumes, container setup |
| PVC Pending | StorageClass and provisioner |
| Service has no endpoints | Selector, Pod labels, Pod readiness |
| Ingress returns 404 | Host/path rule or Ingress Controller |
| Connection refused | Listener, port mapping, Service or controller |
| API cannot reach PostgreSQL | Service DNS, port, Secret, DB health |
| Helm template helper error | `_helpers.tpl` location or helper name |

## 32. Commands to remember

### Cluster

```powershell
kubectl get nodes
kubectl get pods -A
kubectl get namespaces
kubectl config current-context
```

### Workloads

```powershell
kubectl get deployments -n cloudforge-system
kubectl get replicasets -n cloudforge-system
kubectl get pods -n cloudforge-system
kubectl describe pod <pod-name> -n cloudforge-system
kubectl logs <pod-name> -n cloudforge-system
```

### Services and networking

```powershell
kubectl get services -A
kubectl get ingress -A
kubectl get endpointslices -A
kubectl get pods -n ingress-nginx
```

### Storage

```powershell
kubectl get pvc -A
kubectl get pv
kubectl get storageclass
```

### Events

```powershell
kubectl get events -n cloudforge-system `
  --sort-by=.metadata.creationTimestamp
```

### Find a Pod for exec

Do not use `kubectl exec -l ...`; `kubectl exec` does not support
a label selector directly.

In PowerShell:

```powershell
$pod = kubectl get pods `
  -n cloudforge-system `
  -l component=api `
  -o jsonpath='{.items[0].metadata.name}'

kubectl exec -it -n cloudforge-system $pod -- sh
```

### Inspect the API

```powershell
kubectl describe deployment cloudforge-api -n cloudforge-system
kubectl rollout status deployment/cloudforge-api -n cloudforge-system
kubectl rollout history deployment/cloudforge-api -n cloudforge-system
```

---

# PART 8 — COMMON BEGINNER CONFUSIONS

## 33. Remember these distinctions

| Do not confuse | Correct understanding |
|---|---|
| Container and Pod | A Pod is the Kubernetes deployment unit containing one or more containers |
| Pod and Deployment | Deployment manages ReplicaSets and application Pods |
| Deployment and ReplicaSet | Deployment manages rollout; ReplicaSet maintains replica count |
| Pod IP and Service IP | Pod IP can change; Service provides a stable endpoint |
| Service and Ingress | Service provides network access; Ingress describes HTTP routing |
| Ingress and Ingress Controller | Ingress is a rule; controller implements it |
| StatefulSet and high availability | StatefulSet provides stable identity and storage association, not automatic DB HA |
| PVC and PV | PVC requests storage; PV represents provisioned storage |
| ConfigMap and Secret | ConfigMap is for non-sensitive configuration; Secret is for sensitive values |
| Base64 and encryption | Base64 is encoding, not encryption |
| ResourceQuota and LimitRange | Quota controls aggregate namespace usage; LimitRange constrains individual workloads |
| ServiceAccount and RBAC | ServiceAccount provides identity; RBAC grants permissions |
| Helm chart and Helm release | Chart is the package; release is an installed instance |
| Running and Ready | Running means the container is running; Ready means it can receive traffic |
| NetworkPolicy YAML and enforcement | A policy only works when the network plugin enforces it |

## 34. Three especially important principles

**1. Never use Pod IPs as application configuration.**

Use Service DNS names.

**2. Never assume a running Pod is ready to serve traffic.**

Use readiness probes and inspect Service endpoints.

**3. Never assume Kubernetes automatically makes a database highly
available or secure.**

Persistence, backups, replication, RBAC, encryption, and network
isolation need deliberate configuration.

---

# PART 9 — WHAT COMES NEXT

## 35. Current learning checkpoint

The Kubernetes platform work has progressed through:

- Local Kubernetes tools and kind cluster setup.
- Cluster and node verification.
- ingress-nginx installation.
- Kubernetes workload and networking concepts.
- CloudForge Helm chart structure.
- FastAPI and PostgreSQL deployment design.
- Service discovery and persistent storage.
- Resource controls and security concepts.

Use the actual cluster state and repository to verify which resources
are deployed at any given point. A concept being documented does not
automatically mean it is implemented.

## 36. Upcoming D3 — GitOps and observability

The next stage introduces:

### Argo CD

GitOps continuous delivery.

```text
Git repository
     |
     v
Argo CD
     |
     v
Kubernetes cluster
```

Argo CD continuously compares the desired state stored in Git
with the live cluster state and reconciles differences.

### Prometheus

Metrics collection and monitoring.

```text
Kubernetes workloads
       |
       v
Prometheus
       |
       v
Metrics storage and queries
```

### Grafana

Metrics visualization and dashboards.

```text
Prometheus
     |
     v
Grafana
     |
     v
Dashboards and alerts
```

Possible resources and configuration to learn:

- Argo CD Application.
- Git repository structure.
- Prometheus.
- Grafana.
- ServiceMonitor.
- Monitoring ConfigMaps.
- GitOps synchronization.

These are upcoming topics, not assumed to be already installed.

---

# FINAL MENTAL MODEL

```text
                 CLOUD FORGE
                      |
          +-----------+-----------+
          |                       |
       FastAPI                PostgreSQL
          |                       |
     Deployment              StatefulSet
          |                       |
        Pods                    PVC
          |                       |
       Service                  PV
          |
        Ingress
          |
   ingress-nginx
          |
     External traffic


   Kubernetes manages the workloads.

   Helm packages and configures the resources.

   kind provides the local cluster.

   Docker Desktop runs the kind nodes.

   kubectl communicates with the cluster API.

   Argo CD will later manage GitOps delivery.

   Prometheus and Grafana will provide observability.
```

**The core idea:** Kubernetes manages the lifecycle of CloudForge's
application components. Services provide stable communication,
Ingress provides HTTP entry, StatefulSets and persistent volumes
support stateful workloads, and Helm packages the platform's
configuration and resources.

Keep the full `note3.md` as the detailed reference. Use this
`note3_concise.md` for quick revision, understanding architecture,
and remembering how the concepts connect to the CloudForge project.