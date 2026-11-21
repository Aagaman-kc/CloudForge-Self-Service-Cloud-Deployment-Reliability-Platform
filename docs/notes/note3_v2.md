# Note 3 --- Local Kubernetes Cluster, kind, and Ingress Setup

> **Goal of this note:** Install the local Kubernetes tools on Windows,
> create the CloudForge Kubernetes cluster with `kind`, install the
> NGINX Ingress Controller, and verify that the cluster and ingress
> controller are working.
>
> Follow the sections in order. Each section explains **what we are
> adding, why we need it, how it works, and how to verify it**.

------------------------------------------------------------------------

## 1. Start with the big picture

In the previous CloudForge work, we built a FastAPI backend, connected
it to PostgreSQL, containerized the API, and tested it with Docker
Compose.

Now we are moving from running containers directly with Docker to
orchestrating containers with Kubernetes.

Kubernetes needs a cluster. A cluster contains a control plane and one
or more worker nodes. For local development, we will use **kind**
(Kubernetes IN Docker), which runs Kubernetes nodes as Docker
containers.

We will also install **ingress-nginx**, an Ingress Controller that can
receive HTTP traffic and route it to Kubernetes Services based on
Ingress rules.

### Architecture after this note

``` text
                         Your Windows PC
                               |
                 kubectl      |      Browser / curl
                    |         |            |
                    v         |            v
             +-------------+  |     http://localhost:80
             | Kubernetes  |  |            |
             | API server  |  |            |
             +------+------+  |            |
                    ^         |            v
                    |         |   Docker port mapping
                    |         |   host :80 -> node :80
                    |         |            |
                    |         |            v
             +------+-----------------------------+
             |          Docker Desktop             |
             |                                     |
             |  +-------------------------------+  |
             |  | kind node container           |  |
             |  |                               |  |
             |  | Kubernetes control plane      |  |
             |  |                               |  |
             |  |  +-------------------------+  |  |
             |  |  | ingress-nginx           |  |  |
             |  |  | Ingress Controller      |  |  |
             |  |  +-------------------------+  |  |
             |  |                               |  |
             |  +-------------------------------+  |
             +-------------------------------------+

        Later, an Ingress rule will route traffic:
        Client -> Ingress Controller -> Service -> Pod
```

Keep this distinction in mind:

-   **Docker Desktop** provides the container runtime used by kind.
-   **kind** creates and manages a local Kubernetes cluster using
    containers.
-   **kubectl** sends commands to the Kubernetes API server.
-   **Helm** manages Kubernetes application packages (charts).
-   **Task** runs project automation tasks.
-   **ingress-nginx** receives external HTTP/HTTPS traffic and routes it
    according to Ingress resources.

------------------------------------------------------------------------

## 2. Understand the tools before installing them

  -----------------------------------------------------------------------
  Tool                                Responsibility
  ----------------------------------- -----------------------------------
  Docker Desktop                      Runs the Docker engine required by
                                      kind

  kind                                Creates local Kubernetes clusters
                                      using Docker containers

  kubectl                             Communicates with the Kubernetes
                                      API server

  Helm                                Installs and manages Kubernetes
                                      applications using charts

  Task                                Runs repeatable project tasks from
                                      a Taskfile

  ingress-nginx                       Routes incoming HTTP/HTTPS traffic
                                      to Kubernetes Services
  -----------------------------------------------------------------------

### How the tools fit together

``` text
                 Developer
                     |
                     v
                  kubectl
                     |
                     v
             Kubernetes API Server
                     |
                     v
              Kubernetes Cluster
                     |
           +---------+----------+
           |                    |
           v                    v
      Kubernetes             Helm
      resources          installs charts
                                |
                                v
                         Applications such
                         as ingress-nginx
```

We install the tools on Windows, but the Kubernetes node itself runs as
a Linux container managed by Docker.

------------------------------------------------------------------------

## 3. Prerequisite: Start Docker Desktop

### Why do we need Docker running?

kind does not create a virtual machine in the same way as some other
local Kubernetes tools. It creates Kubernetes node containers through
the Docker API.

That means the Docker daemon must be running before kind can create a
cluster.

On Windows:

1.  Open Docker Desktop.
2.  Wait until Docker Desktop reports that its engine is running.
3.  Make sure Docker is using **Linux containers**.
4.  Open PowerShell and verify Docker.

``` powershell
docker version
docker info
```

Both commands should return Docker information without a daemon
connection error.

### Understanding the Docker API error

During setup, the following error appeared:

``` text
to connect to the docker API at npipe:////./pipe/dockerDesktopLinuxEngine;
check if the path is correct and if the daemon is running:
open //./pipe/dockerDesktopLinuxEngine:
The system cannot find the file specified.
```

This means the Docker client could not reach the Docker Desktop Linux
engine through its Windows named pipe.

It does **not** mean that kind or Kubernetes is broken. The usual cause
is that Docker Desktop is not running yet, is still starting, or is not
exposing the expected Linux engine.

Use this troubleshooting sequence:

``` powershell
# Check whether the Docker CLI can reach the daemon
docker version

# Check the active Docker context
docker context ls

# Check the current context
docker context show

# Check the engine
docker info
```

If Docker Desktop is stopped, start it and wait for it to finish
initializing. Then retry `docker version`.

**Important:** Do not continue to `kind create cluster` until the Docker
daemon is reachable.

------------------------------------------------------------------------

## 4. Manually install the Kubernetes tools with winget

We will install the tools individually using Windows Package Manager
(`winget`).

Open PowerShell. Administrator privileges may be required depending on
the package and Windows configuration.

### 4.1 Installation script

``` powershell
# Stop the script when a command reports an error
$ErrorActionPreference = "Stop"

Write-Host "Installing required Kubernetes and DevOps tools..." -ForegroundColor Cyan

# Local Kubernetes cluster manager
winget install --id Kubernetes.kind --accept-source-agreements --accept-package-agreements --silent

# Kubernetes command-line client
winget install --id Kubernetes.kubectl --accept-source-agreements --accept-package-agreements --silent

# Kubernetes package manager
winget install --id Helm.Helm --accept-source-agreements --accept-package-agreements --silent

# Task runner
winget install --id Task.Task --accept-source-agreements --accept-package-agreements --silent
```

### 4.2 What does each command install?

``` powershell
winget install --id Kubernetes.kind
```

Installs kind, which creates local Kubernetes clusters using Docker
containers.

``` powershell
winget install --id Kubernetes.kubectl
```

Installs kubectl, which lets us inspect and manage Kubernetes resources.

``` powershell
winget install --id Helm.Helm
```

Installs Helm, which we will use later to install and manage Kubernetes
packages.

``` powershell
winget install --id Task.Task
```

Installs Task, a task runner that can execute repeatable project
commands defined in a `Taskfile.yml`.

### 4.3 Refresh PATH in the current PowerShell session

After installation, the current PowerShell process may not know about
newly installed executables.

Refresh its PATH:

``` powershell
$env:Path = [System.Environment]::GetEnvironmentVariable("Path", "Machine") + ";" +
            [System.Environment]::GetEnvironmentVariable("Path", "User")
```

This combines the machine-level and user-level PATH values for the
current session.

If a command is still not found, close PowerShell, open a new session,
and try again.

### 4.4 Verify the installations

``` powershell
Write-Host "`nVerifying tool installations..." -ForegroundColor Cyan

kind version
kubectl version --client
helm version
task --version
```

Each command should print a version.

You can also check where Windows finds the executables:

``` powershell
Get-Command kind
Get-Command kubectl
Get-Command helm
Get-Command task
```

If one of these commands cannot be found, check whether the installation
completed and whether its installation directory is included in PATH.

------------------------------------------------------------------------

## 5. Understand the kind cluster configuration

Before creating the cluster, we need a kind configuration file.

The command used in this setup is:

``` powershell
kind create cluster --config kind/cluster.yaml
```

This tells kind to read the cluster definition from:

``` text
CloudForge/
└── kind/
    └── cluster.yaml
```

The configuration file controls details such as:

-   The cluster name.
-   The Kubernetes node role.
-   Port mappings between the Windows host and the kind node.
-   Node labels used by components such as the Ingress Controller.

### Example configuration for a single-node local cluster

If you need a starting point, the following is a minimal
single-control-plane configuration with host ports mapped for HTTP and
HTTPS:

``` yaml
# kind/cluster.yaml
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
name: cloudforge

nodes:
  - role: control-plane
    extraPortMappings:
      - containerPort: 80
        hostPort: 80
        protocol: TCP
      - containerPort: 443
        hostPort: 443
        protocol: TCP
```

The configuration above is an example. If your existing
`kind/cluster.yaml` already contains additional settings, keep those
settings rather than replacing the file blindly.

### Understand extraPortMappings

``` yaml
extraPortMappings:
  - containerPort: 80
    hostPort: 80
    protocol: TCP
```

This maps port 80 on the kind node container to port 80 on the Windows
host.

The same idea applies to port 443 for HTTPS.

``` text
Windows host                 kind node container
------------                 ------------------
localhost:80  ------------>  node port 80
localhost:443 ------------>  node port 443
```

This mapping is important because it allows a browser or `curl.exe`
running on Windows to reach an Ingress Controller listening inside the
kind node.

**Important:** Port mappings are established when the kind node
container is created. If you add or change them after cluster creation,
recreate the cluster for the new mappings to take effect. Recreating a
cluster can delete its local Kubernetes resources.

------------------------------------------------------------------------

## 6. Create the CloudForge Kubernetes cluster

Run the command from the CloudForge repository root:

``` powershell
kind create cluster --config kind/cluster.yaml
```

### What happens during cluster creation?

``` text
kind create cluster
        |
        v
Read kind/cluster.yaml
        |
        v
Pull the kind node image
        |
        v
Create the node container
        |
        v
Start the Kubernetes control plane
        |
        v
Install the Container Network Interface (CNI)
        |
        v
Install the default StorageClass
        |
        v
Update the kubeconfig context
        |
        v
Cluster is ready for kubectl
```

The output from the CloudForge setup showed these successful steps:

``` text
Creating cluster "cloudforge" ...
Ensuring node image ...
Preparing nodes ...
Writing configuration ...
Starting control-plane ...
Installing CNI ...
Installing StorageClass ...
Set kubectl context to "kind-cloudforge"

You can now use your cluster with:

kubectl cluster-info --context kind-cloudforge
```

The important line is:

``` text
Set kubectl context to "kind-cloudforge"
```

kind has configured kubectl to use the newly created cluster.

### What is a kubeconfig context?

A kubeconfig file stores connection information for Kubernetes clusters.

A context tells kubectl which cluster, user, and namespace configuration
to use.

List available contexts:

``` powershell
kubectl config get-contexts
```

Show the active context:

``` powershell
kubectl config current-context
```

For this project, the expected context is:

``` text
kind-cloudforge
```

You can explicitly select it:

``` powershell
kubectl config use-context kind-cloudforge
```

------------------------------------------------------------------------

## 7. Verify the Kubernetes cluster

### 7.1 Check cluster information

``` powershell
kubectl cluster-info
```

This prints the Kubernetes control-plane endpoint and other cluster
information.

### 7.2 Check the nodes

``` powershell
kubectl get nodes
```

Immediately after cluster creation, the node may briefly show:

``` text
NAME                       STATUS     ROLES           AGE   VERSION
cloudforge-control-plane   NotReady   control-plane   12s   v1.36.1
```

A short-lived `NotReady` state immediately after startup can be normal.
Kubernetes components and networking may still be initializing.

A moment later, the same node showed:

``` text
NAME                       STATUS   ROLES           AGE   VERSION
cloudforge-control-plane   Ready    control-plane   53s   v1.36.1
```

`<badge color="success">`{=html}Expected final state:
Ready`</badge>`{=html}

The `Ready` status means the node has passed its Kubernetes node
readiness checks.

If the node remains `NotReady`, investigate before proceeding:

``` powershell
kubectl describe node cloudforge-control-plane
kubectl get pods -A
kubectl get events -A --sort-by=.lastTimestamp
```

### 7.3 Inspect all system pods

``` powershell
kubectl get pods -A
```

The `-A` flag means all namespaces.

The initial CloudForge output included:

``` text
NAMESPACE            NAME                                               READY   STATUS
kube-system          coredns-...                                        1/1     Running
kube-system          etcd-cloudforge-control-plane                      1/1     Running
kube-system          kindnet-...                                        1/1     Running
kube-system          kube-apiserver-cloudforge-control-plane            1/1     Running
kube-system          kube-controller-manager-cloudforge-control-plane   1/1     Running
kube-system          kube-proxy-...                                     1/1     Running
kube-system          kube-scheduler-cloudforge-control-plane            1/1     Running
local-path-storage   local-path-provisioner-...                         1/1     Running
```

### What are these components?

  -----------------------------------------------------------------------
  Component                           Responsibility
  ----------------------------------- -----------------------------------
  kube-apiserver                      Entry point for Kubernetes API
                                      requests

  etcd                                Stores Kubernetes cluster state

  kube-scheduler                      Assigns newly created Pods to nodes

  kube-controller-manager             Runs controllers that reconcile
                                      actual state with desired state

  kube-proxy                          Implements Service networking rules
                                      on the node

  CoreDNS                             Provides DNS resolution inside the
                                      cluster

  kindnet                             Provides cluster networking for
                                      kind

  local-path-provisioner              Provides local persistent-volume
                                      provisioning
  -----------------------------------------------------------------------

At this point, we have a functioning local Kubernetes cluster.

------------------------------------------------------------------------

## 8. Install ingress-nginx

### 8.1 What is an Ingress?

A Kubernetes Service gives a stable network endpoint for a group of
Pods.

An Ingress is a Kubernetes API resource that describes HTTP or HTTPS
routing rules, such as:

-   Route `cloudforge.local/api` to the backend Service.
-   Route `cloudforge.local/` to a frontend Service.
-   Route traffic for one hostname to a particular Service.

However, creating an Ingress resource alone does not make traffic flow.
An **Ingress Controller** must watch Ingress resources and implement
their routing rules.

We will use ingress-nginx.

### Request flow

``` text
Browser / curl.exe
       |
       | HTTP request
       v
Windows localhost:80
       |
       | Docker port mapping
       v
kind node :80
       |
       v
NGINX Ingress Controller
       |
       | Reads Ingress rules
       v
Kubernetes Service
       |
       v
Application Pod
```

At this stage, we are installing the controller. We have not yet created
an application Service or an Ingress rule.

### 8.2 Apply the kind-specific ingress-nginx manifest

Run:

``` powershell
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.11.3/deploy/static/provider/kind/deploy.yaml
```

This downloads and applies the ingress-nginx Kubernetes manifest
designed for kind.

The manifest creates resources including:

-   The `ingress-nginx` namespace.
-   Service accounts.
-   Roles and cluster roles.
-   Role bindings and cluster role bindings.
-   ConfigMaps.
-   Services.
-   The Ingress Controller Deployment.
-   Admission webhook Jobs.
-   The `nginx` IngressClass.
-   The admission webhook configuration.

The output confirmed that these resources were created.

**Version note:** This command pins ingress-nginx controller version
`v1.11.3`. Keep the controller version and Kubernetes version
compatibility in mind when upgrading the cluster or controller. For a
long-lived or production environment, select a currently supported
ingress controller release and follow its official compatibility and
installation documentation.

### 8.3 Wait for the controller Pod to become Ready

``` powershell
kubectl wait --namespace ingress-nginx `
  --for=condition=ready pod `
  --selector=app.kubernetes.io/component=controller `
  --timeout=180s
```

PowerShell uses the backtick (`` ` ``) as a line-continuation character.

The successful output was:

``` text
pod/ingress-nginx-controller-78657859f8-lnthd condition met
```

This means Kubernetes reported the selected controller Pod as Ready.

### 8.4 Inspect ingress-nginx Pods

``` powershell
kubectl get pods -n ingress-nginx
```

The CloudForge output was:

``` text
NAME                                        READY   STATUS      RESTARTS
ingress-nginx-admission-create-...          0/1     Completed   0
ingress-nginx-admission-patch-...            0/1     Completed   0
ingress-nginx-controller-...                1/1     Running     0
```

Interpretation:

-   `ingress-nginx-controller` is the long-running controller Pod. It
    should be `1/1 Running`.
-   `ingress-nginx-admission-create` and `ingress-nginx-admission-patch`
    are one-time Jobs. `Completed` is their successful terminal state.
-   A completed Job Pod does not need to show `1/1 Running`.

### 8.5 Understand the temporary FailedMount event

During startup, the controller Pod briefly reported:

``` text
Warning  FailedMount
MountVolume.SetUp failed for volume "webhook-cert":
secret "ingress-nginx-admission" not found
```

This happened while the admission webhook certificate Secret was not yet
available.

The installation also creates admission Jobs that generate and patch the
webhook configuration. During this startup sequence, the controller may
briefly report that the Secret is missing.

The later output showed:

``` text
Pulling image ...
Pulled image ...
Created container
Started container
RELOAD NGINX reload triggered by a change in configuration
```

And the controller Pod reached:

``` text
1/1 Running
```

The key lesson is to inspect the **current state**, not treat every
transient startup event as a permanent failure.

If the controller does not become Ready, investigate the current Pod and
Job state:

``` powershell
kubectl get pods -n ingress-nginx
kubectl get jobs -n ingress-nginx
kubectl get secrets -n ingress-nginx
kubectl describe pod -n ingress-nginx -l app.kubernetes.io/component=controller
kubectl logs -n ingress-nginx deployment/ingress-nginx-controller
kubectl get events -n ingress-nginx --sort-by=.lastTimestamp
```

Do not manually create a webhook Secret unless you are following the
controller's documented recovery procedure.

------------------------------------------------------------------------

## 9. Understand and test the Ingress Controller

### 9.1 Send a request to localhost

Run:

``` powershell
curl.exe -i http://localhost/
```

The CloudForge response was:

``` http
HTTP/1.1 404 Not Found
Date: Wed, 18 Nov 2026 14:17:27 GMT
Content-Type: text/html
Content-Length: 146
Connection: keep-alive

<html>
<head><title>404 Not Found</title></head>
<body>
<center><h1>404 Not Found</h1></center>
<hr><center>nginx</center>
</body>
</html>
```

### 9.2 Is this 404 an error?

Not necessarily. In this stage of setup, this is an expected and useful
result.

The response identifies NGINX as the server:

``` text
<center>nginx</center>
```

That indicates the request reached the NGINX Ingress Controller.

Why did NGINX return 404?

Because we have installed the controller, but we have not yet created an
Ingress resource that matches the request.

The controller has no application routing rule for the request to `/` on
`localhost`, so it returns its default 404 response.

### Understand the difference

  -----------------------------------------------------------------------
  Result                              Meaning
  ----------------------------------- -----------------------------------
  Connection refused                  Nothing is accepting the connection
                                      at that host port, or the port
                                      mapping is unavailable

  NGINX 404                           The request reached NGINX, but no
                                      matching route was found

  Application 404                     A request reached an application,
                                      but the application did not
                                      recognize the path

  Application 200                     A matching route handled the
                                      request successfully
  -----------------------------------------------------------------------

So, for this checkpoint:

`<badge color="success">`{=html}Ingress controller
reachable`</badge>`{=html}

The NGINX 404 confirms that the HTTP request is reaching the controller.
It does **not** yet prove that application routing works.

### 9.3 Check the IngressClass

``` powershell
kubectl get ingressclass
```

The installation should provide an IngressClass named:

``` text
nginx
```

An Ingress resource can refer to it with:

``` yaml
spec:
  ingressClassName: nginx
```

We will use that class when we create routing rules in a later step.

------------------------------------------------------------------------

## 10. Verify the kind node container and port mappings

Run:

``` powershell
docker ps | findstr cloudforge
```

The CloudForge output included:

``` text
535a6efb5165   kindest/node:v1.36.1   ...   Up 3 minutes
0.0.0.0:80->80/tcp, 0.0.0.0:443->443/tcp,
127.0.0.1:54967->6443/tcp   cloudforge-control-plane
```

This confirms that the kind control-plane node is running as a Docker
container.

### Understand the port mappings

``` text
0.0.0.0:80->80/tcp
```

Host port 80 is mapped to port 80 inside the kind node container.

``` text
0.0.0.0:443->443/tcp
```

Host port 443 is mapped to port 443 inside the kind node container.

``` text
127.0.0.1:54967->6443/tcp
```

The Kubernetes API server port 6443 inside the node is mapped to a
dynamically selected host port, bound to the host loopback address.

This dynamic API port is normal for kind. kubectl uses the endpoint
recorded in kubeconfig; you normally do not need to hardcode it.

### Why do we need the HTTP and HTTPS mappings?

The Ingress Controller runs inside Kubernetes, which itself is running
inside the kind node container.

The host port mappings make the controller reachable from Windows:

``` text
Windows
  |
  | localhost:80
  v
Docker host-port mapping
  |
  v
kind node container :80
  |
  v
ingress-nginx controller
```

If the `80->80` mapping is absent, `curl.exe http://localhost/` may not
reach the controller even when the controller Pod is healthy.

------------------------------------------------------------------------

## 11. Useful verification commands

Run these from PowerShell whenever you need to inspect the local
environment.

### Docker

``` powershell
docker version
docker info
docker ps
```

### kind

``` powershell
kind get clusters
kind get nodes --name cloudforge
```

### kubectl context and cluster

``` powershell
kubectl config current-context
kubectl config get-contexts
kubectl cluster-info
kubectl get nodes -o wide
```

### Kubernetes resources

``` powershell
kubectl get pods -A
kubectl get services -A
kubectl get deployments -A
kubectl get events -A --sort-by=.lastTimestamp
```

### Ingress Controller

``` powershell
kubectl get all -n ingress-nginx
kubectl get ingressclass
kubectl get pods -n ingress-nginx
kubectl logs -n ingress-nginx deployment/ingress-nginx-controller
```

### Host connectivity

``` powershell
curl.exe -i http://localhost/
```

------------------------------------------------------------------------

## 12. Common problems and what they mean

  --------------------------------------------------------------------------------------------------
  Problem                      Likely cause            What to check
  ---------------------------- ----------------------- ---------------------------------------------
  Docker named-pipe error      Docker Desktop Linux    Start Docker Desktop; run `docker version`
                               engine is unavailable   

  `kind` cannot create a node  Docker daemon is not    Run `docker info` and inspect Docker Desktop
                               reachable or has        
                               insufficient resources  

  kubectl uses the wrong       Wrong kubeconfig        `kubectl config current-context`
  cluster                      context is active       

  Node briefly shows           Kubernetes components   Wait, then run `kubectl get nodes` again
  `NotReady`                   are still initializing  

  Node stays `NotReady`        Networking or node      `kubectl describe node` and
                               component problem       `kubectl get pods -A`

  Ingress controller Pod is    Scheduling, image, or   `kubectl describe pod -n ingress-nginx ...`
  Pending                      node issue              

  Webhook Secret temporarily   Admission setup has not Inspect Jobs, Secrets, events, and controller
  missing                      finished                Pod

  Ingress controller never     Image, configuration,   Inspect Pod events and controller logs
  becomes Ready                webhook, or scheduling  
                               issue                   

  `curl localhost` returns     Host port mapping or    Check kind port mappings and controller
  connection refused           controller listener is  status
                               unavailable             

  `curl localhost` returns     No matching Ingress     Create an Ingress resource and matching
  NGINX 404                    route exists yet        Service

  `kubectl get ingressclass`   Ingress manifest did    Reapply the intended controller manifest and
  has no nginx class           not apply successfully  inspect events
  --------------------------------------------------------------------------------------------------

### A useful debugging order

When something does not work, inspect from the outside inward:

``` text
1. Is Docker running?
          |
          v
2. Is the kind node container running?
          |
          v
3. Is the Kubernetes node Ready?
          |
          v
4. Is the ingress-nginx controller Pod Ready?
          |
          v
5. Is host port 80 mapped to node port 80?
          |
          v
6. Does an Ingress resource match the request?
          |
          v
7. Does the target Service have ready endpoints?
          |
          v
8. Are the application Pods healthy?
```

This order prevents debugging application routing before confirming that
the underlying cluster and network path are available.

------------------------------------------------------------------------

## 13. What we have achieved

### Before this checkpoint

``` text
CloudForge backend
       |
       v
Docker Compose
       |
       +---- FastAPI container
       |
       +---- PostgreSQL container

No local Kubernetes cluster yet.
```

### After this checkpoint

``` text
Windows development machine
       |
       +---- Docker Desktop
       |        |
       |        v
       |    kind node container
       |        |
       |        +---- Kubernetes control plane
       |        |
       |        +---- CoreDNS
       |        |
       |        +---- kind networking
       |        |
       |        +---- local-path provisioner
       |        |
       |        +---- ingress-nginx controller
       |
       +---- kubectl
       |        |
       |        +---- talks to kind-cloudforge
       |
       +---- Helm
       |
       +---- Task
```

You have now practised:

-   Installing Kubernetes tooling on Windows with winget.
-   Understanding the Docker daemon requirement for kind.
-   Creating a local Kubernetes cluster.
-   Understanding kubeconfig contexts.
-   Inspecting Kubernetes nodes and system Pods.
-   Understanding the purpose of Kubernetes control-plane components.
-   Installing an Ingress Controller.
-   Understanding IngressClass and the role of an Ingress resource.
-   Mapping host ports into a kind node.
-   Distinguishing an expected NGINX 404 from a connectivity failure.
-   Debugging Kubernetes resources with `kubectl describe`,
    `kubectl logs`, and events.

------------------------------------------------------------------------

## 14. What comes next?

The Ingress Controller is installed, but it does not yet route traffic
to a CloudForge application.

The next logical checkpoint is to deploy a small application into
Kubernetes and connect the resources:

``` text
                 Browser / curl.exe
                         |
                         v
                    localhost:80
                         |
                         v
                 ingress-nginx
                         |
                         v
                 Ingress resource
                         |
                         v
                  Kubernetes Service
                         |
                         v
                    Deployment
                         |
                         v
                       Pod
                         |
                         v
                  FastAPI application
```

That next step will introduce or reinforce:

1.  Kubernetes Deployment.
2.  Pod labels and selectors.
3.  ClusterIP Service.
4.  Ingress resource with `ingressClassName: nginx`.
5.  Host-based or path-based routing.
6.  End-to-end testing from Windows with `curl.exe`.

Do not expect `http://localhost/` to return the CloudForge application
until those routing resources exist.

------------------------------------------------------------------------

## 15. Quick revision questions

Try to answer these without looking at the explanations.

1.  Why must Docker Desktop be running before kind creates a cluster?
2.  What is kind?
3.  What is the responsibility of kubectl?
4.  What is the purpose of Helm?
5.  What does refreshing PATH accomplish?
6.  What is a kubeconfig context?
7.  Why might a node briefly show `NotReady` immediately after cluster
    creation?
8.  What is the responsibility of the Kubernetes API server?
9.  What does CoreDNS do?
10. What does the local-path provisioner provide?
11. What is an Ingress resource?
12. Why do we need an Ingress Controller?
13. What does ingress-nginx do?
14. Why does the kind configuration map host port 80 to container port
    80?
15. What does `kubectl wait --for=condition=ready` do?
16. Why can admission webhook Jobs show `Completed`?
17. What did the temporary missing webhook Secret indicate?
18. Why is an NGINX 404 different from connection refused?
19. Why did `curl.exe http://localhost/` return an NGINX 404 at this
    stage?
20. What must we create before ingress-nginx can route traffic to
    FastAPI?

### Answers

1.  kind uses Docker containers as Kubernetes nodes, so it needs the
    Docker daemon.
2.  kind is a tool for running local Kubernetes clusters using Docker
    containers.
3.  kubectl sends commands and resource requests to the Kubernetes API
    server.
4.  Helm installs and manages Kubernetes applications packaged as
    charts.
5.  It makes newly installed command-line executables discoverable in
    the current PowerShell session.
6.  A context selects the cluster, user, and namespace configuration
    kubectl should use.
7.  The control plane, networking, and node components may still be
    initializing.
8.  It is the Kubernetes API entry point and processes cluster resource
    requests.
9.  CoreDNS provides DNS resolution for Services and other names inside
    the cluster.
10. It provides local persistent-volume provisioning for the development
    cluster.
11. It is a Kubernetes resource describing HTTP/HTTPS routing rules.
12. An Ingress resource is only a routing description; a controller
    implements those rules.
13. It receives HTTP/HTTPS traffic and routes it according to configured
    Ingress resources.
14. It allows Windows host traffic to reach the Ingress Controller
    through the kind node.
15. It waits until the selected Kubernetes resource meets the requested
    condition or the timeout expires.
16. They are one-time setup Jobs, not long-running application Pods.
17. The webhook certificate Secret had not yet been created or become
    available during startup.
18. An NGINX 404 means the request reached NGINX but no matching route
    was found; connection refused means the connection could not be
    established.
19. The controller was reachable, but no matching application Ingress
    rule had been created.
20. We need an application Deployment and Pods, a Service selecting
    those Pods, and an Ingress resource that routes to the Service.

------------------------------------------------------------------------

## 16. The one-minute explanation

In this checkpoint, we prepared a local Kubernetes environment for
CloudForge on Windows. We installed kind, kubectl, Helm, and Task using
winget. Because kind runs Kubernetes nodes as Docker containers, Docker
Desktop's Linux engine had to be running first.

We created the `cloudforge` cluster from `kind/cluster.yaml`. kind
started a control-plane node, installed networking and storage
components, and configured the kubectl context as `kind-cloudforge`. The
node briefly showed `NotReady` while it initialized, then became
`Ready`.

Next, we installed ingress-nginx using the kind-specific deployment
manifest. We waited for its controller Pod to become Ready and inspected
its namespace. A temporary missing admission Secret appeared during
startup, but the controller subsequently started successfully.

Finally, we sent a request to `http://localhost/`. NGINX returned 404.
This was expected: it proved that traffic reached the Ingress
Controller, but no Ingress rule existed yet to route the request to an
application.

Remember the core architecture:

``` text
Docker Desktop
      |
      v
kind Kubernetes node
      |
      v
Kubernetes control plane
      |
      v
ingress-nginx controller
      |
      v
Ingress rule (next checkpoint)
      |
      v
Service
      |
      v
FastAPI Pod
```

**The cluster is running and the Ingress Controller is reachable. The
next task is to deploy an application and create the Service and Ingress
resources that connect it to incoming traffic.**


# PART II — KUBERNETES WORKLOADS, NETWORKING, STORAGE, AND PLATFORM DESIGN

> **Why this part was added:** The first part of Note 3 established the local `kind` cluster and made the NGINX Ingress Controller reachable. This part continues from that exact checkpoint. It does not replace the original setup walkthrough. It explains the Kubernetes objects that turn a running cluster into a platform capable of hosting CloudForge and tenant applications.
>
> **Learning rule:** For every object, understand four things: (1) what problem it solves, (2) which object creates or depends on it, (3) how traffic or data flows through it, and (4) which command or file proves that it exists.

------------------------------------------------------------------------

## 17. The Kubernetes mental model: desired state and reconciliation

Before learning individual resources, understand the most important Kubernetes idea: you describe the state you want, and Kubernetes continuously works to make the real cluster match that description.

### 17.1 Imperative thinking versus declarative thinking

In a traditional script, you might say:

1. Start a container.
2. If it crashes, start it again.
3. If the machine restarts, start it again.
4. If traffic increases, start another copy.
5. If a copy becomes unhealthy, stop sending traffic to it.

Your script must implement all of those behaviours.

In Kubernetes, you normally declare the desired result in YAML. For example:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cloudforge-api
  namespace: cloudforge-system
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cloudforge
      component: api
  template:
    metadata:
      labels:
        app: cloudforge
        component: api
    spec:
      containers:
        - name: api
          image: cloudforge-api:latest
          ports:
            - containerPort: 8000
```

This says: "I want a Deployment named `cloudforge-api`, and I want it to maintain two API Pods that carry these labels."

It does not say exactly how to start each Pod, how to recover from a crash, or which node to use. Kubernetes controllers and node agents perform that work.

### 17.2 The control loop

The general reconciliation process is:

```text
You write desired state in YAML
          |
          v
kubectl sends the request to kube-apiserver
          |
          v
API server authenticates, authorizes, validates,
and stores the accepted object in etcd
          |
          v
Controllers observe the new desired state
          |
          v
Controllers create or update dependent objects
          |
          v
Scheduler assigns unscheduled Pods to nodes
          |
          v
Kubelet on each selected node asks the container
runtime to create and run the containers
          |
          v
Probes and status reporting reveal actual health
          |
          v
Controllers continue reconciling differences
```

The API server is the control-plane entry point. etcd stores cluster state. Controllers compare desired state with observed state and take action. The scheduler selects a node for a Pod that has not yet been assigned. The kubelet on that node makes sure the Pod's containers are running as specified.

A kubeconfig context tells `kubectl` which cluster, identity/credentials, and default namespace configuration to use. Do not assume every kubeconfig identity is represented by a client certificate; the credential mechanism depends on the cluster setup.

### 17.3 What happens when a Pod is deleted manually?

Suppose a Deployment declares three replicas. You delete one Pod:

```powershell
kubectl delete pod -n cloudforge-system cloudforge-api-xxxxx
```

The Deployment's desired replica count remains three. Its ReplicaSet observes that only two matching Pods remain and creates a replacement. The replacement normally receives a different generated Pod name.

That is reconciliation. You removed one instance, but you did not change the desired state.

### 17.4 Desired state is not the same as current state

Use these commands to compare what Kubernetes has been asked to maintain with what is currently running:

```powershell
kubectl get deployment -n cloudforge-system cloudforge-api -o yaml
kubectl get rs -n cloudforge-system
kubectl get pods -n cloudforge-system -o wide
kubectl describe deployment -n cloudforge-system cloudforge-api
```

`spec` generally describes the desired configuration. `status` reports observed information such as available replicas and conditions. A resource can exist while its desired state has not yet been achieved.

### 17.5 Why this matters for CloudForge

CloudForge is a platform project. A platform should not merely start a container once. It should describe workloads, keep them running, expose them through stable networking, attach storage where required, and make their state observable.

The declarative model is also the foundation for Helm and the future GitOps workflow. Helm renders and manages Kubernetes resources. In a later GitOps checkpoint, Argo CD will compare the desired configuration in Git with the live cluster and reconcile differences.

------------------------------------------------------------------------

## 18. Namespaces: logical separation inside one cluster

A namespace is a logical scope for names and many Kubernetes resources. It helps organize a cluster into teams, applications, or platform areas.

### 18.1 Why namespaces exist

Imagine that CloudForge hosts several applications. If every resource lived in the `default` namespace, it would become difficult to understand which Deployment, Service, Secret, or Pod belongs to which application.

Namespaces let us group related resources:

```text
One Kubernetes cluster: cloudforge
|
+-- kube-system
|   +-- CoreDNS
|   +-- kube-proxy
|   +-- control-plane components
|
+-- ingress-nginx
|   +-- NGINX Ingress Controller
|   +-- admission resources
|
+-- cloudforge-system
|   +-- CloudForge API Deployment
|   +-- CloudForge API Service
|   +-- PostgreSQL StatefulSet
|   +-- PostgreSQL Service
|   +-- PostgreSQL Secret
|   +-- CloudForge Ingress
|
+-- cf-sample-app
    +-- sample application resources
    +-- tenant Service and Ingress
    +-- ServiceAccount
    +-- ResourceQuota and LimitRange
```

This is the intended organizational model for the CloudForge work. Always verify the live cluster before assuming every example resource has already been installed:

```powershell
kubectl get namespaces
kubectl get all -n cloudforge-system
kubectl get all -n cf-sample-app
kubectl get all -n ingress-nginx
```

### 18.2 Create and inspect a namespace

```powershell
kubectl create namespace cf-sample-app
kubectl get namespaces
kubectl describe namespace cf-sample-app
```

A declarative namespace manifest looks like this:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: cf-sample-app
  labels:
    app.kubernetes.io/part-of: cloudforge
    cloudforge.io/tenant: sample
```

Apply it with:

```powershell
kubectl apply -f namespace.yaml
```

### 18.3 Namespaced and cluster-scoped resources

Many application resources are namespaced: Pods, Deployments, ReplicaSets, StatefulSets, Services, ConfigMaps, Secrets, ServiceAccounts, PVCs, Ingresses, ResourceQuotas, and LimitRanges.

Some resources are cluster-scoped, meaning they are not contained inside one namespace. Examples include Nodes, Namespaces themselves, PersistentVolumes, StorageClasses, ClusterRoles, ClusterRoleBindings, and IngressClasses.

This distinction matters when running commands. For a namespaced resource, specify the namespace:

```powershell
kubectl get pods -n cloudforge-system
kubectl get services -n cloudforge-system
kubectl get ingress -n cloudforge-system
```

Use `-A` or `--all-namespaces` when you intentionally want to inspect all namespaces:

```powershell
kubectl get pods -A
```

### 18.4 Namespace is not automatically a security boundary

A namespace provides organization and a scope for names. It does not, by itself, guarantee that one tenant cannot access another tenant's resources or network traffic.

Security requires additional controls:

- RBAC determines who can read or change Kubernetes API objects.
- NetworkPolicy can restrict Pod network communication when the CNI enforces it.
- ResourceQuota and LimitRange constrain resource consumption.
- Secrets and service-account permissions must be scoped carefully.
- Admission policies can reject unsafe workloads.

Do not describe namespaces alone as strong tenant isolation.

### 18.5 Service DNS across namespaces

A Service can normally be reached by its short name from a Pod in the same namespace. For example, a Pod in `cloudforge-system` can connect to:

```text
cloudforge-postgres:5432
```

A Pod in another namespace should use a namespace-qualified name:

```text
cloudforge-postgres.cloudforge-system:5432
```

The fully qualified Service DNS name is typically:

```text
cloudforge-postgres.cloudforge-system.svc.cluster.local
```

The exact cluster DNS suffix can be configured, but `cluster.local` is the common default.

### 18.6 Useful namespace commands

```powershell
kubectl get ns
kubectl get all -n cloudforge-system
kubectl get all -n cf-sample-app
kubectl get resourcequota -A
kubectl get limitrange -A
kubectl config view --minify
```

------------------------------------------------------------------------

## 19. Pods: the smallest deployable unit

A Pod is the smallest deployable unit Kubernetes schedules onto a node. It contains one or more tightly coupled containers that share certain resources, including the Pod network namespace and any volumes mounted into them.

### 19.1 A Pod is not the same thing as a container

A container is a runtime instance of an image. A Pod is a Kubernetes object that provides the environment in which one or more containers run.

Most application Pods contain one main application container. A Pod can also contain helper or sidecar containers when they need to share the same lifecycle, network namespace, or mounted volumes.

```text
Kubernetes node
    |
    +-- Pod: cloudforge-api-abcde
          |
          +-- Container: api
          |      image: cloudforge-api:latest
          |      port: 8000
          |
          +-- Shared Pod network namespace
          +-- Optional shared volumes
```

Containers in the same Pod can communicate over `localhost` because they share the Pod network namespace. Separate Pods have separate network identities and should communicate through Kubernetes networking, commonly via a Service.

### 19.2 Why Pods are usually managed by controllers

You can create a Pod directly, but a standalone Pod does not provide the higher-level replica management and rollout behaviour that a Deployment or StatefulSet provides.

If a standalone Pod is deleted, Kubernetes does not automatically create a replacement just because that Pod used to exist. If a Pod is owned by a Deployment's ReplicaSet, the controller creates a replacement to satisfy the desired replica count.

For normal long-running CloudForge applications, use a Deployment or StatefulSet rather than relying on a manually created standalone Pod.

### 19.3 Inspect a Pod

```powershell
kubectl get pods -n cloudforge-system -o wide
kubectl describe pod -n cloudforge-system <pod-name>
kubectl logs -n cloudforge-system <pod-name>
kubectl logs -n cloudforge-system <pod-name> --previous
```

`--previous` is useful when a container restarted and you need the logs from its previous instance.

### 19.4 Execute a command inside a Pod

First retrieve a Pod name using its labels:

```powershell
$pod = kubectl get pods -n cloudforge-system -l component=api -o jsonpath='{.items[0].metadata.name}'
$pod
```

Then open a shell if the image contains one:

```powershell
kubectl exec -it -n cloudforge-system $pod -- sh
```

For a specific command:

```powershell
kubectl exec -n cloudforge-system $pod -- printenv
```

Important: `kubectl exec` does not support a general `-l` label selector flag. Use `kubectl get pods -l ...` to obtain a Pod name, then pass that name to `kubectl exec`.

### 19.5 Pod lifecycle and statuses

Common Pod phases and displayed statuses include:

- `Pending`: the Pod has been accepted but is not yet fully running. It may be waiting for scheduling, image download, volume attachment, or another prerequisite.
- `Running`: the Pod is bound to a node and at least one container is running or starting. This does not guarantee that the application is ready to receive traffic.
- `Succeeded`: all containers completed successfully and will not be restarted.
- `Failed`: all containers terminated and at least one failed.
- `Unknown`: Kubernetes cannot determine the Pod state, often because it cannot communicate with the node.

`CrashLoopBackOff` is a container waiting reason displayed by kubectl, not a Pod phase. It means a container repeatedly starts, exits, and is being restarted with increasing backoff delays.

`ImagePullBackOff` means Kubernetes cannot pull the requested image and is retrying with backoff. In a local kind cluster, a common cause is that the image exists in Docker Desktop but has not been loaded into the kind node's container runtime.

### 19.6 CloudForge local image workflow

Build the API image from the repository root:

```powershell
docker build -t cloudforge-api:latest ./backend
```

Load it into the kind cluster:

```powershell
kind load docker-image cloudforge-api:latest --name cloudforge
```

Verify that the node runtime can see the image:

```powershell
docker exec cloudforge-control-plane crictl images | findstr cloudforge-api
```

This is important because Docker Desktop's image store and the kind node's container runtime are distinct contexts. A successful local `docker images` command does not, by itself, prove that a Pod can use that image.

------------------------------------------------------------------------

## 20. Labels and selectors: how Kubernetes connects objects

Labels are key-value metadata attached to Kubernetes objects. Selectors are queries that find objects carrying matching labels.

Labels are one of the most important concepts in Kubernetes because Deployments, ReplicaSets, Services, and many policies use selectors to identify related Pods.

### 20.1 Example labels

```yaml
metadata:
  labels:
    app: cloudforge
    component: api
    app.kubernetes.io/name: cloudforge
    app.kubernetes.io/component: api
```

The labels describe the Pod. They do not create networking or ownership by themselves. A controller or Service uses a selector to find objects with matching labels.

### 20.2 Selector matching

A selector such as:

```yaml
selector:
  matchLabels:
    app: cloudforge
    component: api
```

matches Pods that have both labels with those exact values.

A Pod with `app: cloudforge` but `component: postgres` does not match this selector.

### 20.3 Inspect labels

```powershell
kubectl get pods -n cloudforge-system --show-labels
kubectl get pods -n cloudforge-system -l component=api
kubectl get pods -n cloudforge-system -l 'app=cloudforge,component=api'
```

### 20.4 Labels are the connection between a Service and its Pods

A Service does not normally point to a particular Pod name. It selects Pods by labels. Kubernetes then maintains the Service's backend endpoint information as matching Pods become ready or stop being eligible.

```text
Service selector:
  app=cloudforge
  component=api
          |
          v
Find Pods carrying both labels
          |
          v
Eligible Pod endpoints are published
          |
          v
Traffic can be sent to those endpoints
```

### 20.5 Selector consistency is critical

For a Deployment, the selector must match the labels in its Pod template. If they do not match, Kubernetes rejects the object or the controller cannot manage the intended Pods.

For a Service, a selector mismatch commonly results in no endpoints. The Service object may exist and have a ClusterIP, but requests will not reach the intended Pods.

Diagnose with:

```powershell
kubectl describe service -n cloudforge-system cloudforge-api
kubectl get endpointslice -n cloudforge-system -l kubernetes.io/service-name=cloudforge-api
kubectl get pods -n cloudforge-system --show-labels
```

Modern Kubernetes uses EndpointSlices as the scalable representation of Service backends. `kubectl get endpoints` may also be useful for a simpler view, but EndpointSlices are the modern API.

------------------------------------------------------------------------

## 21. ReplicaSets: keeping a requested number of Pods

A ReplicaSet ensures that a specified number of matching Pod replicas exist.

### 21.1 The problem a ReplicaSet solves

Suppose you want three copies of the CloudForge API. If one Pod crashes or is deleted, you do not want to manually create another one. The ReplicaSet observes the mismatch and creates a replacement.

```text
Desired replicas: 3

Current Pods:
  api-a   Running
  api-b   Running
  api-c   Running

One Pod is deleted:
  api-a   Running
  api-b   Running

ReplicaSet sees 2 instead of 3
          |
          v
Creates replacement Pod
          |
          v
api-d   Running

Current replicas return to 3
```

### 21.2 ReplicaSet YAML example

You will usually create a Deployment instead of writing a ReplicaSet directly, but the following illustrates what a ReplicaSet manages:

```yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: cloudforge-api-rs
  namespace: cloudforge-system
spec:
  replicas: 2
  selector:
    matchLabels:
      app: cloudforge
      component: api
  template:
    metadata:
      labels:
        app: cloudforge
        component: api
    spec:
      containers:
        - name: api
          image: cloudforge-api:latest
          ports:
            - containerPort: 8000
```

### 21.3 Why do we use Deployments instead?

A ReplicaSet maintains replica count, but a Deployment adds declarative rollout management. The Deployment creates and manages ReplicaSets so it can roll out a new Pod template version and roll back to a previous revision.

In normal application deployments, create a Deployment and let it manage ReplicaSets.

### 21.4 Inspect ReplicaSets

```powershell
kubectl get rs -n cloudforge-system
kubectl describe rs -n cloudforge-system <replicaset-name>
kubectl get rs -n cloudforge-system -o wide
```

------------------------------------------------------------------------

## 22. Deployments: stateless application management

A Deployment is the normal Kubernetes controller for stateless, replicated applications such as a FastAPI API server, frontend, worker, or other service whose replicas can be replaced without needing stable individual identities.

### 22.1 What a Deployment provides

A Deployment manages:

- The desired number of Pod replicas.
- ReplicaSets that represent versions of the Pod template.
- Rolling updates when the Pod template changes.
- Rollback to an earlier Deployment revision.
- Declarative scaling.

A Deployment does not give each Pod a permanent identity. Pod names are generated and can change during rescheduling, restart, scaling, or rollout.

### 22.2 Ownership chain

```text
Deployment: cloudforge-api
       |
       | manages
       v
ReplicaSet: cloudforge-api-<template-hash>
       |
       | manages
       v
Pods:
  cloudforge-api-<hash>-<suffix>
  cloudforge-api-<hash>-<suffix>
```

This is the core ownership chain:

**Deployment → ReplicaSet → Pods**

The Deployment manages the ReplicaSet. The ReplicaSet creates and deletes Pods to maintain the desired count.

### 22.3 CloudForge API Deployment example

A simplified version of the API Deployment looks like this:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: cloudforge-api
  namespace: cloudforge-system
  labels:
    app: cloudforge
    component: api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: cloudforge
      component: api
  template:
    metadata:
      labels:
        app: cloudforge
        component: api
    spec:
      serviceAccountName: cloudforge
      containers:
        - name: api
          image: cloudforge-api:latest
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8000
          env:
            - name: CF_DATABASE_URL
              valueFrom:
                secretKeyRef:
                  name: cloudforge-postgres
                  key: database-url
            - name: CF_SERVICE_VERSION
              value: "1.0.0"
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
          livenessProbe:
            httpGet:
              path: /health
              port: http
```

This is an educational example. The exact live chart may have additional security context, resources, environment variables, probe timings, and configuration. Treat the chart in the repository as the source of truth for the actual implementation.

### 22.4 Why must selector labels match template labels?

The Deployment selector says which Pods belong to the Deployment. The Pod template says which labels new Pods receive.

These must agree:

```yaml
spec:
  selector:
    matchLabels:
      app: cloudforge
      component: api
  template:
    metadata:
      labels:
        app: cloudforge
        component: api
```

A Deployment's selector is immutable after creation in current Kubernetes APIs. Choose it carefully at the beginning. Changing it later may require recreating the Deployment rather than simply editing the selector.

### 22.5 Scale a Deployment

```powershell
kubectl scale deployment cloudforge-api -n cloudforge-system --replicas=2
kubectl get deployment cloudforge-api -n cloudforge-system
kubectl get pods -n cloudforge-system -l component=api -o wide
```

This changes the desired replica count. The Deployment's ReplicaSet creates or deletes Pods until the count matches.

The same desired count can be written in the chart values and applied through Helm. If Helm owns the resource, prefer changing the chart values and running a Helm upgrade so the declared configuration remains consistent with the live cluster.

### 22.6 Rolling update

A rolling update replaces old Pods with new Pods according to the Deployment strategy. The default strategy is RollingUpdate.

When the Pod template changes—for example, the image tag changes—the Deployment creates a new ReplicaSet and gradually moves replicas from the old version to the new one.

Useful commands:

```powershell
kubectl rollout status deployment/cloudforge-api -n cloudforge-system
kubectl rollout history deployment/cloudforge-api -n cloudforge-system
kubectl describe deployment cloudforge-api -n cloudforge-system
```

### 22.7 Roll back

```powershell
kubectl rollout undo deployment/cloudforge-api -n cloudforge-system
```

A rollback restores a previous Deployment revision. For Helm-managed resources, also consider Helm release history and `helm rollback`, because Helm tracks chart release revisions separately.

### 22.8 Deployment versus StatefulSet

| Question | Deployment | StatefulSet |
|---|---|---|
| Typical workload | Stateless API/frontend/worker | Stateful database or clustered system |
| Pod identity | Generated and replaceable | Stable ordinal identity |
| Pod storage | Often ephemeral or shared as designed | Commonly one PVC per Pod |
| Scale order | Generally interchangeable replicas | Ordered identity and lifecycle semantics |
| CloudForge example | FastAPI API | PostgreSQL |

A Deployment can mount persistent volumes, and a StatefulSet can run applications other than databases. The distinction is about identity and lifecycle requirements, not a strict rule that every database must use StatefulSet.

------------------------------------------------------------------------

## 23. StatefulSets: stable identity for stateful workloads

A StatefulSet manages Pods that need stable identities and often stable storage associations. It is appropriate for workloads such as databases and clustered systems where each replica may have a distinct identity.

### 23.1 Why a database has different needs

A stateless API replica can usually be replaced by another identical replica. The application should not depend on a particular Pod name or local disk.

A PostgreSQL instance is different. Its data must survive a Pod replacement. The database needs a persistent volume, and the identity of the database Pod should remain predictable.

A StatefulSet gives Pods stable ordinal names such as:

```text
cloudforge-postgres-0
cloudforge-postgres-1
cloudforge-postgres-2
```

For a single-instance CloudForge PostgreSQL deployment, the expected Pod is:

```text
cloudforge-postgres-0
```

### 23.2 Stable identity and storage association

```text
StatefulSet: cloudforge-postgres
       |
       +-- Pod cloudforge-postgres-0
       |       |
       |       +-- PVC data-cloudforge-postgres-0
       |               |
       |               +-- PersistentVolume
       |
       +-- Pod cloudforge-postgres-1
               |
               +-- PVC data-cloudforge-postgres-1
```

Each ordinal gets its own PVC from the StatefulSet's `volumeClaimTemplates`. The association between ordinal and claim is stable across Pod replacement.

### 23.3 Simplified PostgreSQL StatefulSet

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: cloudforge-postgres
  namespace: cloudforge-system
spec:
  serviceName: cloudforge-postgres
  replicas: 1
  selector:
    matchLabels:
      app: cloudforge
      component: postgres
  template:
    metadata:
      labels:
        app: cloudforge
        component: postgres
    spec:
      containers:
        - name: postgres
          image: postgres:16-alpine
          ports:
            - name: postgres
              containerPort: 5432
          env:
            - name: POSTGRES_DB
              value: cloudforge
            - name: POSTGRES_USER
              value: cloudforge
          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data
          readinessProbe:
            exec:
              command: ["sh", "-c", "pg_isready -U cloudforge -d cloudforge"]
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 1Gi
```

The real CloudForge chart may source credentials from a Secret and define resource limits, liveness probes, security context, and storage class details. The example above focuses on the StatefulSet relationship.

### 23.4 What does `serviceName` mean?

A StatefulSet's `spec.serviceName` identifies the Service associated with the StatefulSet's network identity. For stable per-Pod DNS records, the governing Service is normally a **headless Service**, defined with:

```yaml
spec:
  clusterIP: None
```

Do not assume a Service is headless just because a StatefulSet references its name. Inspect the actual Service YAML.

The CloudForge chart described in the existing project setup has a regular ClusterIP Service named `cloudforge-postgres`. That Service provides a stable DNS name for the API to connect to. Unless the actual manifest sets `clusterIP: None`, do not describe it as headless or claim that it creates the per-Pod DNS behaviour of a headless Service.

A normal ClusterIP Service is sufficient for the API's simple connection target:

```text
cloudforge-postgres.cloudforge-system.svc.cluster.local:5432
```

### 23.5 StatefulSet does not automatically provide database high availability

A StatefulSet with `replicas: 1` gives the database a stable Pod identity and persistent storage claim. It does not create a replicated PostgreSQL cluster, automatic primary election, synchronous replication, or automatic failover.

One PostgreSQL Pod means one database instance. If it becomes unavailable, the workload can be restarted or rescheduled, but the application still experiences an outage while the database is unavailable.

High availability requires a database replication and failover design, not merely increasing the StatefulSet replica count. Running multiple ordinary PostgreSQL Pods with independent PVCs does not automatically make them one coherent database cluster.

### 23.6 Inspect the StatefulSet and its PVC

```powershell
kubectl get statefulsets -n cloudforge-system
kubectl describe statefulset cloudforge-postgres -n cloudforge-system
kubectl get pods -n cloudforge-system -l component=postgres
kubectl get pvc -n cloudforge-system
```

The claim created by the example naming pattern is:

```text
data-cloudforge-postgres-0
```

The exact claim name is derived from the volume claim template name and StatefulSet Pod name.

------------------------------------------------------------------------

## 24. Services: stable networking for changing Pods

Pods are replaceable. Their IP addresses can change when they are recreated. A Service provides a stable virtual network endpoint and selects a set of backend Pods.

### 24.1 Why do we need a Service?

Imagine that a Deployment has three API Pods:

```text
cloudforge-api-a   10.244.0.10
cloudforge-api-b   10.244.0.11
cloudforge-api-c   10.244.0.12
```

If a Pod is replaced, its IP may change. Clients should not need to track every Pod IP.

A Service provides a stable name and ClusterIP. It selects Pods by labels and sends traffic to eligible endpoints.

```text
Client
  |
  v
Service: cloudforge-api
ClusterIP: stable virtual IP
  |
  +----> API Pod A
  +----> API Pod B
  +----> API Pod C
```

### 24.2 ClusterIP Service

A ClusterIP Service is the default Service type. It exposes a stable virtual IP inside the cluster.

CloudForge's API Service can be represented by:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: cloudforge-api
  namespace: cloudforge-system
spec:
  type: ClusterIP
  selector:
    app: cloudforge
    component: api
  ports:
    - name: http
      port: 80
      targetPort: 8000
      protocol: TCP
```

Understand the port fields:

- `port: 80` is the port clients use on the Service.
- `targetPort: 8000` is the destination port on the selected Pod.
- `containerPort: 8000` in the Pod template documents the port the container listens on; it does not itself publish the application outside the Pod.

The Service DNS name is:

```text
cloudforge-api.cloudforge-system.svc.cluster.local
```

Within the same namespace, the short name `cloudforge-api` is normally sufficient.

### 24.3 Service selector and EndpointSlices

The Service selector:

```yaml
selector:
  app: cloudforge
  component: api
```

matches Pods that have both labels. Kubernetes maintains EndpointSlice objects that represent the selected backend endpoints.

Inspect them:

```powershell
kubectl get service cloudforge-api -n cloudforge-system
kubectl describe service cloudforge-api -n cloudforge-system
kubectl get endpointslice -n cloudforge-system -l kubernetes.io/service-name=cloudforge-api
```

If the Service exists but has no backend endpoints, check:

1. Does the Service selector match the Pod labels?
2. Are the Pods in the same namespace as the Service?
3. Are the Pods ready?
4. Does the Service targetPort match the port the application actually listens on?

### 24.4 Other Service types

| Type | Purpose | Typical use |
|---|---|---|
| ClusterIP | Stable internal endpoint | API-to-database, internal microservices |
| NodePort | Opens a port on each node | Basic external access or infrastructure integrations |
| LoadBalancer | Requests an external load balancer from a supporting environment | Cloud load balancer exposure |
| ExternalName | Maps a Service name to an external DNS name | DNS alias for an external dependency |

A NodePort is not automatically required for the CloudForge kind Ingress path described earlier. The kind-specific ingress controller setup and host port mappings determine how traffic enters the local cluster.

### 24.5 Test internal Service connectivity

If a suitable diagnostic image is available in the cluster, you can run a temporary Pod to test DNS and TCP connectivity. For example, a BusyBox Pod can test basic DNS resolution, while a purpose-built diagnostic image can test HTTP or PostgreSQL connections.

Do not assume a particular diagnostic image is already present. In an offline or restricted environment, image pulling may fail. Prefer using an existing application Pod when possible.

------------------------------------------------------------------------

## 25. Ingress: HTTP routing into the cluster

The first part of this note installed ingress-nginx and proved that requests reach it. This section connects that checkpoint to actual CloudForge application routing.

### 25.1 Ingress resource versus Ingress Controller

These two names are related but different:

- **Ingress resource:** a Kubernetes object that declares host/path routing rules and the Service backends.
- **Ingress Controller:** the running software that watches Ingress resources and configures the data plane to implement those rules.

Creating an Ingress resource without a functioning controller does not make the route work.

### 25.2 CloudForge request path

```text
Windows browser or curl.exe
          |
          | Host: cloudforge.localhost
          v
Windows localhost:80
          |
          v
Docker host-port mapping
          |
          v
kind node container :80
          |
          v
NGINX Ingress Controller
          |
          | matches host and path
          v
Ingress resource
          |
          | backend Service reference
          v
cloudforge-api Service
          |
          | Service selector / EndpointSlice
          v
Ready FastAPI Pod :8000
```

The Ingress backend references a Service by name and port. It does not normally route directly to a Pod name.

### 25.3 Example Ingress

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: cloudforge
  namespace: cloudforge-system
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
                  number: 80
```

This says that requests for the host `cloudforge.localhost` with paths beginning at `/` should be forwarded to the `cloudforge-api` Service on Service port 80.

### 25.4 Why the hostname matters

The HTTP Host header is part of host-based routing. A request to `http://localhost/` has a different host value from a request to `http://cloudforge.localhost/`.

If the Ingress rule expects `cloudforge.localhost`, a request using `localhost` may not match it.

On Windows, test the intended host while forcing it to resolve to the local machine:

```powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/health
```

`--resolve` tells curl to connect to `127.0.0.1` for that hostname while retaining the hostname in the HTTP request. This avoids depending on external DNS for the local test.

### 25.5 What does the Ingress Controller do with the rule?

The controller watches the Kubernetes API for Ingress resources that it is configured to handle. It reads the hostname, path, IngressClass, and Service backend information and updates its routing configuration.

The exact implementation depends on the controller. In this CloudForge setup, ingress-nginx is the controller.

### 25.6 IngressClass

The IngressClass identifies which controller should handle the Ingress. The CloudForge rule uses:

```yaml
spec:
  ingressClassName: nginx
```

Inspect it with:

```powershell
kubectl get ingressclass
kubectl describe ingressclass nginx
```

### 25.7 Ingress is not a Service type

A Service exposes a stable endpoint for selected Pods. An Ingress defines HTTP/HTTPS routing rules to Services. The controller implements those rules. These are separate layers and should not be conflated.

------------------------------------------------------------------------

## 26. ConfigMaps and Secrets: configuration versus sensitive values

Application images should not need to be rebuilt every time a deployment environment changes. Kubernetes provides ConfigMaps and Secrets to inject configuration into Pods.

### 26.1 ConfigMap

A ConfigMap stores non-confidential configuration such as a feature flag, log level, or public application setting.

Example:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: cloudforge-api-config
  namespace: cloudforge-system
data:
  LOG_LEVEL: "INFO"
  FEATURE_METRICS: "true"
```

A Pod can consume these values as environment variables:

```yaml
envFrom:
  - configMapRef:
      name: cloudforge-api-config
```

Or mount ConfigMap keys as files. The correct method depends on how the application reads its configuration.

### 26.2 Secret

A Secret is intended for confidential values such as database passwords, API tokens, or private keys.

The CloudForge PostgreSQL credentials belong in a Secret rather than being hardcoded directly into the application image.

Example using `stringData`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: cloudforge-postgres
  namespace: cloudforge-system
type: Opaque
stringData:
  POSTGRES_DB: cloudforge
  POSTGRES_USER: cloudforge
  POSTGRES_PASSWORD: replace-with-a-local-development-password
  database-url: postgresql+psycopg://cloudforge:replace-me@cloudforge-postgres:5432/cloudforge
```

`stringData` lets a manifest provide ordinary text values. The API server converts those values into the Secret's stored `data` representation.

### 26.3 Base64 is encoding, not encryption

When a Secret is displayed using its `data` field, values are Base64-encoded. Base64 is a reversible encoding scheme, not encryption.

Do not assume a Secret is safe merely because the value looks like a Base64 string.

Kubernetes Secret data is not automatically encrypted at rest in etcd in every cluster configuration. Encryption at rest must be configured where required. RBAC must also limit which users and service accounts can read Secrets. Avoid printing secret values in terminal logs or committing real credentials to Git.

### 26.4 Reference a Secret from a Pod

A single key can be injected as an environment variable:

```yaml
env:
  - name: CF_DATABASE_URL
    valueFrom:
      secretKeyRef:
        name: cloudforge-postgres
        key: database-url
```

Or all keys can be exposed as environment variables with `envFrom`, if the keys and application environment names are appropriate:

```yaml
envFrom:
  - secretRef:
      name: cloudforge-postgres
```

Use the narrowest method that fits the application. Do not expose database passwords to containers that do not need them.

### 26.5 ConfigMap versus Secret

| Question | ConfigMap | Secret |
|---|---|---|
| Intended content | Non-sensitive configuration | Sensitive configuration |
| Example | Log level, feature flag | Password, token, private key |
| Value representation | Plain text | Commonly Base64 in `data`; `stringData` accepts plain text input |
| Encryption guarantee | No | Not automatic; configure encryption at rest where required |
| Access control | RBAC | RBAC, with particular care because values are sensitive |

### 26.6 CloudForge Helm values and secret hygiene

The local CloudForge chart currently uses development-oriented values for the PostgreSQL database and connection string. This is convenient for a local learning cluster, but a plaintext password in `values.yaml` is not production-safe.

For production, use an appropriate secret-management workflow such as an external secret manager, sealed/encrypted secret workflow, or a deployment pipeline that injects secret values securely. Do not treat Base64 as a security boundary.

------------------------------------------------------------------------

## 27. ServiceAccounts and RBAC: workload identity and API permissions

A ServiceAccount is an identity used by a Pod when it communicates with the Kubernetes API. It is not the same as a human user identity.

### 27.1 Why does a Pod need an identity?

Some applications need to query Kubernetes resources or perform operations through the API. For example, a platform controller may need to create Deployments or inspect Pods.

A Pod can be assigned a ServiceAccount:

```yaml
spec:
  serviceAccountName: cloudforge
```

If no ServiceAccount is specified, Kubernetes normally assigns the namespace's `default` ServiceAccount.

### 27.2 A ServiceAccount does not automatically grant permissions

Creating a ServiceAccount does not grant it broad API access. Permissions are granted through RBAC objects such as Role, ClusterRole, RoleBinding, and ClusterRoleBinding.

```text
Pod
 |
 | uses
 v
ServiceAccount
 |
 | identity is referenced by RBAC binding
 v
Role / ClusterRole
 |
 | defines allowed verbs and resources
 v
Kubernetes API authorization
```

A Role grants permissions within one namespace. A ClusterRole can describe permissions that apply across namespaces or to cluster-scoped resources. A RoleBinding grants a Role or ClusterRole to a subject within one namespace. A ClusterRoleBinding grants a ClusterRole at cluster scope.

### 27.3 Example least-privilege Role

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: sample-app-reader
  namespace: cf-sample-app
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
```

This Role allows read operations on Pods and Services in `cf-sample-app`. It does not grant write access, and it does not grant access to resources in other namespaces.

A RoleBinding connects it to a ServiceAccount:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: sample-app-reader-binding
  namespace: cf-sample-app
subjects:
  - kind: ServiceAccount
    name: sample-app
    namespace: cf-sample-app
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: sample-app-reader
```

### 27.4 Avoid unnecessary API tokens

A Pod that does not need to call the Kubernetes API should not receive an API credential unnecessarily. A common hardening setting is:

```yaml
spec:
  automountServiceAccountToken: false
```

Apply this only when the workload does not need the mounted token. A controller that must call the Kubernetes API needs an intentional identity and RBAC design.

### 27.5 Verify permissions

```powershell
kubectl get serviceaccounts -n cloudforge-system
kubectl get roles,rolebindings -n cloudforge-system
kubectl auth can-i get pods --as=system:serviceaccount:cf-sample-app:sample-app -n cf-sample-app
```

The `kubectl auth can-i` command is useful for checking the effective authorization result. Use it to verify both allowed and denied operations.

### 27.6 IRSA is specific to EKS

In an EKS environment, IAM Roles for Service Accounts (IRSA) associates a Kubernetes ServiceAccount with an AWS IAM role using the cluster's OIDC identity provider and a trust policy. This is an AWS/EKS integration, not a generic Kubernetes ServiceAccount feature.

The local kind cluster can teach the Kubernetes ServiceAccount and RBAC concepts, but it does not by itself reproduce the AWS OIDC/IRSA integration.

------------------------------------------------------------------------

## 28. ResourceQuota and LimitRange: controlling resource consumption

A multi-tenant platform needs to prevent one namespace from consuming unlimited cluster resources. Kubernetes provides ResourceQuota and LimitRange for complementary purposes.

### 28.1 ResourceQuota: namespace-wide budget

A ResourceQuota limits aggregate resource consumption or object counts within a namespace.

For example, a tenant namespace might be limited to:

- A maximum number of Pods.
- A total CPU request budget.
- A total memory request budget.
- A total CPU limit budget.
- A total memory limit budget.
- A maximum number of Services or PVCs.

Example:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: sample-app-quota
  namespace: cf-sample-app
spec:
  hard:
    pods: "10"
    requests.cpu: "2"
    requests.memory: 2Gi
    limits.cpu: "4"
    limits.memory: 4Gi
    persistentvolumeclaims: "5"
```

This is a namespace-wide aggregate budget, not a per-container limit.

### 28.2 LimitRange: per-object defaults and bounds

A LimitRange can set default resource requests and limits and define minimum or maximum values for containers or Pods in a namespace.

Example:

```yaml
apiVersion: v1
kind: LimitRange
metadata:
  name: sample-app-limits
  namespace: cf-sample-app
spec:
  limits:
    - type: Container
      defaultRequest:
        cpu: 100m
        memory: 128Mi
      default:
        cpu: 500m
        memory: 512Mi
      min:
        cpu: 50m
        memory: 64Mi
      max:
        cpu: "1"
        memory: 1Gi
```

When a new Pod is admitted, applicable LimitRange defaults can fill in omitted requests or limits. The minimum and maximum values constrain the admitted container settings.

### 28.3 The difference

| Resource | Scope | Main question it answers |
|---|---|---|
| ResourceQuota | Aggregate namespace budget | How much can this namespace consume in total? |
| LimitRange | Individual container/Pod defaults and bounds | How much may one container or Pod request or limit? |

A tenant can have a reasonable per-container limit but still create too many containers. ResourceQuota addresses the aggregate budget. Conversely, a namespace can have an aggregate quota but still allow one container to request an unreasonable share unless per-object limits are set. The two work together.

### 28.4 Quota and resource requests

ResourceQuota may require Pods to specify requests or limits for the relevant resource categories. A LimitRange can supply defaults for newly admitted Pods when values are omitted. Check the actual quota and admission messages rather than assuming all Pods receive defaults in every configuration.

### 28.5 Inspect quotas and limits

```powershell
kubectl get resourcequota -n cf-sample-app
kubectl describe resourcequota -n cf-sample-app sample-app-quota
kubectl get limitrange -n cf-sample-app
kubectl describe limitrange -n cf-sample-app sample-app-limits
```

### 28.6 Why this matters to CloudForge

CloudForge is intended to become a self-service platform. If tenants can request environments, the platform needs guardrails. ResourceQuota and LimitRange are Kubernetes-level controls that complement CloudForge's own product-level environment limits and cost model.

------------------------------------------------------------------------

## 29. NetworkPolicy: controlling Pod-to-Pod communication

By default, Pods can generally communicate with other Pods in the cluster, subject to the cluster's networking implementation. NetworkPolicy provides a declarative way to describe which ingress and egress connections are allowed for selected Pods.

### 29.1 Why network policy matters

Suppose the `cf-sample-app` namespace contains a sample application. You may want:

- The Ingress Controller to reach the application Pods.
- The application to reach only the dependencies it needs.
- Unrelated tenant Pods to be unable to connect to the application.

NetworkPolicy can express such intent, but enforcement depends on the cluster network plugin.

### 29.2 Example policy concept

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-ingress-controller
  namespace: cf-sample-app
spec:
  podSelector:
    matchLabels:
      app: sample-app
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-nginx
      ports:
        - protocol: TCP
          port: 8000
```

This example selects Pods labelled `app: sample-app` and describes an ingress rule allowing TCP port 8000 from Pods in the `ingress-nginx` namespace. A complete policy design must account for the actual source Pods and any other required traffic, such as DNS or application dependencies.

### 29.3 Critical kind limitation: policy enforcement depends on the CNI

A NetworkPolicy object can be accepted by the API server even when the active network plugin does not enforce it. The default kindnet setup does not provide full NetworkPolicy enforcement.

Therefore:

- Do not assume that applying a NetworkPolicy means traffic is actually blocked.
- The sample-app chart's NetworkPolicy is described as disabled with `networkPolicy.enabled: false` in the current learning setup.
- Before relying on NetworkPolicy for tenant isolation, install and validate a CNI that supports enforcement, such as a properly configured Calico or Cilium deployment.
- Test both allowed and denied traffic paths.

### 29.4 Policy is not a substitute for RBAC

NetworkPolicy controls network traffic between Pods. RBAC controls access to the Kubernetes API. They protect different paths and should be designed together.

------------------------------------------------------------------------

## 30. Persistent storage: PV, PVC, and StorageClass

Containers are replaceable. Data that must survive container or Pod replacement needs persistent storage.

### 30.1 The storage problem

A container's writable filesystem is generally tied to that container instance. If a database container is replaced and its data lived only in that writable layer, the data could be lost.

PostgreSQL must write its database files to persistent storage.

### 30.2 The three important objects

- **PersistentVolume (PV):** a cluster storage resource representing provisioned storage.
- **PersistentVolumeClaim (PVC):** a namespaced request for storage with a requested size and access mode.
- **StorageClass:** a definition describing how storage can be dynamically provisioned.

```text
Pod needs persistent data
          |
          v
Pod mounts a PVC
          |
          v
PVC requests capacity and access mode
          |
          v
StorageClass selects a provisioner
          |
          v
Provisioner creates or assigns a PV
          |
          v
PVC binds to PV
          |
          v
Pod mounts the volume at its configured path
```

### 30.3 PVC example

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: postgres-data
  namespace: cloudforge-system
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
```

A PVC says, in effect: "I need 1 GiB of storage with this access mode." It is not itself the physical storage volume.

### 30.4 ReadWriteOnce does not mean one Pod in every case

`ReadWriteOnce` means the volume can be mounted read-write by a single node at a time. It should not be simplified to "exactly one Pod" because multiple Pods on the same node may be able to use a volume depending on the storage driver and attachment behaviour.

Other access modes have different semantics and availability depends on the storage implementation.

### 30.5 StorageClass and dynamic provisioning

Inspect available StorageClasses:

```powershell
kubectl get storageclass
kubectl describe storageclass
```

In a kind development cluster, a local-path provisioner may provide dynamic local storage. The exact namespace and configuration depend on how the provisioner was installed; verify with:

```powershell
kubectl get pods -A | findstr /i "local-path"
kubectl get storageclass
```

Do not assume the provisioner's namespace solely from its name.

### 30.6 StatefulSet volumeClaimTemplates

A StatefulSet can create one PVC for each Pod ordinal using `volumeClaimTemplates`:

```yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes:
        - ReadWriteOnce
      resources:
        requests:
          storage: 1Gi
```

For Pod `cloudforge-postgres-0`, the resulting claim name follows the pattern:

```text
data-cloudforge-postgres-0
```

The Pod mounts that claim at the PostgreSQL data directory, commonly `/var/lib/postgresql/data` for the official PostgreSQL image.

### 30.7 What happens if a Pod is deleted?

Deleting a StatefulSet Pod does not normally delete its associated PVC. The StatefulSet controller can recreate the Pod with the same ordinal and reattach the associated claim, subject to storage and node availability.

However, do not assume every storage object is retained forever. PVC/PV deletion and reclaim behaviour depends on the StatefulSet PVC retention policy, the PVC lifecycle, and the PV reclaim policy. Inspect these settings before deleting storage-related resources.

### 30.8 Diagnose a Pending PVC

```powershell
kubectl get pvc -n cloudforge-system
kubectl describe pvc -n cloudforge-system <claim-name>
kubectl get pv
kubectl get storageclass
kubectl get events -n cloudforge-system --sort-by=.lastTimestamp
```

A PVC may remain Pending because no matching PV exists, no default StorageClass is available, the provisioner is not running, the requested access mode or capacity cannot be satisfied, or the storage backend encountered an error.

### 30.9 Storage is not the same as backup

A PVC provides persistence relative to Pod/container lifecycle. It does not automatically provide off-cluster backup, point-in-time recovery, disaster recovery, or database replication.

For production PostgreSQL, design backups, restore tests, retention, encryption, monitoring, and a recovery objective separately.

------------------------------------------------------------------------

## 31. Health checks: startup, readiness, and liveness probes

A process can be running without being ready to serve traffic. Kubernetes probes allow the platform to distinguish different health states.

### 31.1 Liveness probe

A liveness probe asks: "Is this container still healthy enough to keep running?"

If the liveness probe fails repeatedly according to its configured thresholds, kubelet restarts the container.

Use liveness to detect a process that is stuck or cannot recover by itself. Avoid making a liveness probe depend on an external service such as PostgreSQL. If the database has a temporary outage, restarting every API Pod may make the incident worse.

### 31.2 Readiness probe

A readiness probe asks: "Should this Pod receive traffic right now?"

If readiness fails, the Pod is not considered ready for normal Service traffic. Its endpoint is removed from the set of ready backends until it becomes ready again. A readiness failure does not, by itself, restart the container.

For the CloudForge API, `/readyz` can check whether the application is ready to serve requests, including whether it can reach PostgreSQL.

### 31.3 Startup probe

A startup probe is useful for applications that need a long initialization period. While the startup probe has not succeeded, Kubernetes does not run the liveness or readiness probes. This prevents a slow-starting application from being killed by liveness checks before initialization completes.

### 31.4 Comparison

| Probe | Question | Failure effect |
|---|---|---|
| Startup | Has the application finished starting? | Liveness/readiness are held until startup succeeds; repeated failure eventually restarts the container |
| Readiness | Can this Pod receive traffic now? | Pod is not ready and is removed from ready Service endpoints |
| Liveness | Is this container stuck or unhealthy enough to restart? | Container is restarted after configured failure threshold |

### 31.5 CloudForge API endpoints

The intended API design uses:

- `/health` for liveness: confirms the process is alive and able to respond. It should not depend on a database query.
- `/readyz` for readiness: can check database connectivity and other dependencies needed to serve requests.

For example, a successful `/readyz` response may report:

```json
{
  "status": "ready",
  "checks": {
    "database": "ok"
  }
}
```

The PostgreSQL container uses `pg_isready` to check whether the database server is accepting connections.

### 31.6 Probe example

```yaml
startupProbe:
  httpGet:
    path: /health
    port: 8000
  periodSeconds: 5
  failureThreshold: 30
readinessProbe:
  httpGet:
    path: /readyz
    port: 8000
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /health
    port: 8000
  periodSeconds: 10
  failureThreshold: 3
```

This is an illustrative configuration. The correct values depend on startup duration, application behaviour, and desired recovery time.

### 31.7 Why `Running` does not mean `Ready`

`kubectl get pods` can show a Pod in `Running` phase while its readiness column is `0/1`. The container process is running, but the readiness check has not passed. A Service should not send normal traffic to a Pod that is not ready.

Inspect probe failures with:

```powershell
kubectl describe pod -n cloudforge-system <pod-name>
kubectl logs -n cloudforge-system <pod-name>
kubectl get events -n cloudforge-system --sort-by=.lastTimestamp
```

------------------------------------------------------------------------

## 32. Putting the pieces together: CloudForge request and database flow

This section combines the objects into one end-to-end picture. Use it as the reference model when debugging a request from Windows.

### 32.1 The outside-to-inside request path

Assume the user runs:

```powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/readyz
```

The request follows this path:

```text
1. curl.exe runs on Windows
       |
       | Connects to 127.0.0.1:80
       | Sends Host: cloudforge.localhost
       v
2. Docker host-port mapping
       |
       | Windows host port 80 -> kind node port 80
       v
3. kind control-plane node container
       |
       v
4. ingress-nginx controller
       |
       | Matches host cloudforge.localhost and path /readyz
       v
5. CloudForge Ingress resource
       |
       | Backend: cloudforge-api Service, port 80
       v
6. cloudforge-api ClusterIP Service
       |
       | Uses selector labels to find matching ready Pods
       | EndpointSlice lists eligible backend endpoints
       v
7. FastAPI API Pod, container port 8000
       |
       | Handles GET /readyz
       v
8. FastAPI readiness handler checks database connectivity
       |
       | Resolves cloudforge-postgres using cluster DNS
       v
9. cloudforge-postgres Service, port 5432
       |
       | Selects PostgreSQL Pod endpoint
       v
10. PostgreSQL StatefulSet Pod
       |
       | Executes database connectivity query, such as SELECT 1
       v
11. PostgreSQL response returns to FastAPI
       |
       v
12. FastAPI returns readiness JSON
       |
       v
13. Response travels back through the network path to curl.exe
```

### 32.2 Why the API uses a Service name instead of a Pod IP

The database Pod can be replaced. Its IP address can change. The API should not need to be rebuilt or reconfigured every time that happens.

The API connects to the stable Service DNS name:

```text
cloudforge-postgres:5432
```

Because the API and PostgreSQL Service are in the same namespace, the short Service name is sufficient. A namespace-qualified DNS name is also valid.

### 32.3 What proves the full path works?

A successful readiness response such as:

```json
{"status":"ready","checks":{"database":"ok"}}
```

is strong evidence that:

- The Windows request reached the Ingress Controller.
- The Ingress rule matched the requested host/path.
- The Ingress backend Service was found.
- The API Service had a usable backend endpoint.
- The FastAPI Pod handled the request.
- The API resolved and reached PostgreSQL through the database Service.
- The database accepted the check query.

It does not prove production-grade high availability, backup recovery, security isolation, or performance under load. Those require separate tests.

### 32.4 A successful API `/health` is a narrower check

`/health` should demonstrate that the API process can respond. It should not be interpreted as proof that PostgreSQL is available.

`/readyz` can include the database dependency check. This is why the endpoints serve different purposes.

### 32.5 Debug from the outside inward

If the request fails, follow the same path in reverse order of dependency, beginning with the earliest layer:

```powershell
# 1. Is Docker running?
docker info

# 2. Is the kind node running?
docker ps | findstr cloudforge

# 3. Is the Kubernetes node Ready?
kubectl get nodes

# 4. Is the Ingress Controller healthy?
kubectl get pods -n ingress-nginx

# 5. Does the Ingress exist and match the host?
kubectl get ingress -n cloudforge-system
kubectl describe ingress -n cloudforge-system cloudforge

# 6. Does the API Service exist?
kubectl get service cloudforge-api -n cloudforge-system

# 7. Does the Service have backend endpoints?
kubectl get endpointslice -n cloudforge-system -l kubernetes.io/service-name=cloudforge-api

# 8. Are API Pods ready?
kubectl get pods -n cloudforge-system -l component=api -o wide

# 9. Is PostgreSQL healthy?
kubectl get pods -n cloudforge-system -l component=postgres
kubectl get pvc -n cloudforge-system

# 10. Inspect application logs and events
kubectl logs -n cloudforge-system deployment/cloudforge-api
kubectl get events -n cloudforge-system --sort-by=.lastTimestamp
```

This avoids debugging the database before confirming that the HTTP request can reach the API.

------------------------------------------------------------------------

## 33. Helm: packaging and managing CloudForge resources

Helm is the Kubernetes package manager used by this project. A Helm chart groups templates and default values so that a set of Kubernetes resources can be installed and upgraded together.

### 33.1 Why use Helm?

Without Helm, you could maintain separate YAML files for every Deployment, Service, Secret, StatefulSet, and Ingress. You would need to coordinate names, labels, image tags, resource settings, and environment-specific changes manually.

Helm provides:

- A chart structure for packaging related Kubernetes resources.
- `values.yaml` for configurable defaults.
- Templates that render Kubernetes manifests.
- Release tracking for installs and upgrades.
- A consistent way to install the same application with different values.

Helm renders templates from chart files and supplied values, then manages the resulting Kubernetes resources as a release. Do not describe Helm as literally executing `kubectl apply -f -` for every installation; its release management and upgrade behaviour are more involved.

### 33.2 CloudForge chart layout

The CloudForge platform chart is located at:

```text
platform/
└── charts/
    ├── app-template/
    │   ├── Chart.yaml
    │   ├── values.yaml
    │   └── templates/
    │
    └── cloudforge/
        ├── Chart.yaml
        ├── values.yaml
        ├── .helmignore
        └── templates/
            ├── _helpers.tpl
            ├── serviceaccount.yaml
            ├── postgres-secret.yaml
            ├── postgres-service.yaml
            ├── postgres-statefulset.yaml
            ├── api-deployment.yaml
            ├── api-service.yaml
            └── ingress.yaml
```

The CloudForge chart contains three chart-root files and eight template files in this checkpoint. The app-template chart is a separate chart for tenant applications. Helpers are scoped to their chart; a helper in one chart is not automatically available in another chart.

### 33.3 Chart.yaml

`Chart.yaml` describes the chart metadata, such as its name, version, and application version.

Example:

```yaml
apiVersion: v2
name: cloudforge
description: CloudForge platform chart
type: application
version: 0.1.0
appVersion: "1.0.0"
```

The chart version and application version are different concepts. The chart version changes when the chart package changes. The application version describes the application being deployed.

### 33.4 values.yaml

`values.yaml` holds configurable defaults, such as:

- API image and tag.
- API replica count and port.
- API resource requests and limits.
- PostgreSQL image and storage request.
- Database settings.
- Ingress enabled state, class, and hostname.

Templates reference these values so you can change configuration without rewriting every Kubernetes manifest.

### 33.5 Templates

The files under `templates/` are Go-template-based Kubernetes manifests. Helm evaluates template expressions and renders ordinary Kubernetes YAML.

The `_helpers.tpl` file contains reusable named template helpers. The underscore prefix means Helm treats it as a helper file rather than a standalone manifest template.

In this chart, helpers can centralize common labels, names, and the generated database connection string. Keep helpers in the `templates/` directory of the chart that uses them.

### 33.6 CloudForge PostgreSQL connection string

The chart helper is designed to produce a connection URL in this form:

```text
postgresql+psycopg://cloudforge:cloudforge@cloudforge-postgres:5432/cloudforge
```

The components are:

- `postgresql+psycopg`: SQLAlchemy dialect and driver.
- `cloudforge:cloudforge`: username and password in the local development example.
- `cloudforge-postgres`: Kubernetes Service DNS name.
- `5432`: PostgreSQL Service port.
- `/cloudforge`: database name.

The application uses the Service DNS name, not a Pod IP. The real password must be handled as a secret in a secure deployment workflow.

### 33.7 Validate a chart before installing

Run from the CloudForge repository root:

```powershell
helm lint .\platform\charts\cloudforge
```

Render the chart locally:

```powershell
helm template cloudforge .\platform\charts\cloudforge --namespace cloudforge-system
```

Render a particular template for inspection:

```powershell
helm template cloudforge .\platform\charts\cloudforge --namespace cloudforge-system --show-only templates/api-deployment.yaml
```

`helm lint` can emit informational recommendations, such as a missing icon. An informational recommendation is not necessarily a chart validation failure. Read the final lint status.

### 33.8 Install or upgrade the release

The release name is `cloudforge` and the namespace is `cloudforge-system`:

```powershell
helm upgrade --install cloudforge .\platform\charts\cloudforge --namespace cloudforge-system --create-namespace
```

`upgrade --install` is useful because it installs the release if it does not exist and upgrades it if it already exists.

Inspect it:

```powershell
helm list -n cloudforge-system
helm status cloudforge -n cloudforge-system
helm get values cloudforge -n cloudforge-system
helm get manifest cloudforge -n cloudforge-system
```

### 33.9 Helm release versus Kubernetes resources

A Helm release is Helm's managed installation record. It is not itself a Pod or a Service. The chart renders Kubernetes resources; those resources are created and reconciled by Kubernetes controllers.

This is the relationship:

```text
Chart files + values.yaml + overrides
                 |
                 v
             Helm render
                 |
                 v
       Kubernetes resource manifests
                 |
                 v
       Kubernetes API server accepts them
                 |
                 v
       Controllers reconcile resources
                 |
                 v
       Pods, Services, PVCs, Ingress, etc.
```

### 33.10 Common Helm troubleshooting

- `Error: path ... not found`: verify that the chart directory exists and that the command is run from the expected repository root.
- `repo platform not found`: this can be a secondary symptom of an invalid local chart path or incorrectly interpreted chart reference; check the path before assuming a repository must be added.
- Template helper not defined: verify `_helpers.tpl` is inside the correct chart's `templates/` directory and that the helper name matches the call.
- A chart renders but Pods fail: Helm rendering succeeded, but runtime problems may remain. Inspect Pods, events, image availability, PVCs, and logs.
- An app-template helper is missing in the CloudForge chart: helpers are not global across independent charts. Define the helper in the chart that needs it.

### 33.11 Helm and GitOps are related but not identical

Helm packages and manages resources. Argo CD will later use Git as the desired-state source and can render Helm charts as part of its application reconciliation. Helm does not automatically make a project GitOps-based merely because the project uses charts.

------------------------------------------------------------------------

## 34. CloudForge repository map: where each Kubernetes concept lives

This section connects the concepts to the repository files so that the notes are useful while working in the project.

### 34.1 Platform chart files

| File | Responsibility | Kubernetes concept |
|---|---|---|
| `platform/charts/cloudforge/Chart.yaml` | Chart metadata | Helm chart |
| `platform/charts/cloudforge/values.yaml` | Configurable defaults | Helm values |
| `platform/charts/cloudforge/.helmignore` | Files excluded from chart packaging | Helm packaging |
| `platform/charts/cloudforge/templates/_helpers.tpl` | Reusable names, labels, and URL helpers | Helm template helpers |
| `templates/serviceaccount.yaml` | CloudForge workload identity | ServiceAccount |
| `templates/postgres-secret.yaml` | PostgreSQL credentials/configuration | Secret |
| `templates/postgres-service.yaml` | Stable database network endpoint | Service |
| `templates/postgres-statefulset.yaml` | PostgreSQL Pod identity and persistent data | StatefulSet, PVC template, probes |
| `templates/api-deployment.yaml` | FastAPI application Pods and configuration | Deployment, labels, probes, resources |
| `templates/api-service.yaml` | Stable API network endpoint | Service |
| `templates/ingress.yaml` | External HTTP host/path routing | Ingress |

The paths in the table are relative to `platform/charts/cloudforge/` for the template entries.

### 34.2 Separate tenant chart

`platform/charts/app-template/` is a separate chart intended for tenant applications. It is not the same release as the CloudForge platform chart.

The tenant chart can provide reusable patterns such as:

- A Deployment for a tenant app.
- A Service selecting tenant Pods.
- An optional Ingress.
- A ServiceAccount.
- ResourceQuota and LimitRange configuration.
- An optional NetworkPolicy, controlled by a chart value.

The current sample NetworkPolicy is described as disabled with `networkPolicy.enabled: false`. Also remember that kindnet does not enforce NetworkPolicy by default.

### 34.3 CloudForge platform namespace

The intended platform namespace is:

```text
cloudforge-system
```

The CloudForge platform chart is installed as Helm release:

```text
cloudforge
```

These names are different: a Helm release name identifies the installation in Helm, while the namespace scopes the Kubernetes resources.

### 34.4 Sample tenant namespace

The sample tenant namespace used in the learning design is:

```text
cf-sample-app
```

It is intended to hold the sample application resources and its tenant-level controls. Verify which objects are actually deployed before treating the namespace map as a live inventory.

### 34.5 Inspect the current cluster against the repository

```powershell
kubectl get namespaces
kubectl get all -n cloudforge-system
kubectl get all -n cf-sample-app
kubectl get ingress -A
kubectl get pvc -A
kubectl get resourcequota -A
kubectl get limitrange -A
helm list -A
```

Use the repository chart and the live cluster together. The chart explains desired configuration; `kubectl` reveals current runtime state.

------------------------------------------------------------------------

## 35. Common beginner confusions — precise answers

### 35.1 Is a Pod the same as a Deployment?

No. A Pod is the deployable unit containing containers. A Deployment is a controller that manages ReplicaSets and therefore the Pods. You normally create a Deployment for a stateless app rather than creating individual Pods manually.

### 35.2 Does a Deployment directly create Pods?

The ownership chain is Deployment → ReplicaSet → Pods. The Deployment manages ReplicaSets; a ReplicaSet creates and maintains Pods.

### 35.3 Does a Service create Pods?

No. A Service provides a stable network endpoint and selects matching Pods. A Deployment or StatefulSet manages the Pods.

### 35.4 Does a Service select Pods by name?

Normally no. A Service uses a label selector. Pod names are replaceable; labels provide the stable grouping mechanism.

### 35.5 Does an Ingress route directly to a Pod?

No. An Ingress rule references a Service backend. The Service selects eligible Pod endpoints.

### 35.6 Does an Ingress resource itself run a proxy?

No. The Ingress resource is configuration. An Ingress Controller such as ingress-nginx watches it and implements the routing.

### 35.7 Does `containerPort` expose a container to Windows?

No. `containerPort` documents a port the container is expected to listen on. A Service, Ingress Controller, NodePort, LoadBalancer, or other networking configuration is needed for access through the relevant network path.

### 35.8 Is `Running` the same as `Ready`?

No. Running indicates that the Pod is in the Running phase. Readiness indicates whether it should receive normal Service traffic. A Running Pod can show `0/1` ready.

### 35.9 Does readiness failure restart a container?

No. Readiness failure makes the Pod unready and removes it from ready Service endpoints. Liveness failure can cause a container restart after its failure threshold is reached.

### 35.10 Does liveness check whether the database is healthy?

It generally should not. Liveness should check whether the application process is alive and recoverable. Readiness may check required dependencies such as PostgreSQL.

### 35.11 Does a StatefulSet make PostgreSQL highly available?

No. It provides stable Pod identity and storage association. A one-replica PostgreSQL StatefulSet is still one database instance. Database replication and failover require a separate architecture.

### 35.12 Is a PVC the physical disk?

No. A PVC is a request for storage. It binds to a PV, which is backed by a storage system. A StorageClass can define dynamic provisioning behaviour.

### 35.13 Does `ReadWriteOnce` mean only one Pod can mount it?

Not exactly. It means read-write mounting by one node at a time. Multiple Pods on that node may be possible depending on the storage implementation.

### 35.14 Is a namespace a security boundary?

Not by itself. Namespaces organize resources and scope names. RBAC, NetworkPolicy, admission controls, and other security mechanisms provide the relevant protections.

### 35.15 Does creating a ServiceAccount grant API permissions?

No. The ServiceAccount provides an identity. RBAC bindings grant permissions to that identity.

### 35.16 Is Base64 encryption?

No. Base64 is reversible encoding. Use proper secret management, access control, and encryption-at-rest configuration where required.

### 35.17 Does applying NetworkPolicy guarantee enforcement in kind?

No. The CNI must support and enforce NetworkPolicy. Default kindnet does not provide that enforcement.

### 35.18 Does Helm replace Kubernetes controllers?

No. Helm packages, renders, installs, and upgrades resources. Kubernetes controllers still reconcile Deployments, StatefulSets, Services, and other resources.

### 35.19 Does a successful `helm install` mean the app is healthy?

Not necessarily. It means Helm completed its release operation. The Pods may still be Pending, failing to pull images, waiting for PVCs, or failing probes. Check rollout status and runtime state.

### 35.20 Why can a Service exist but have no traffic?

Common causes include a selector mismatch, Pods in a different namespace, Pods not ready, or an incorrect targetPort. Inspect labels and EndpointSlices.

------------------------------------------------------------------------

## 36. Practical CloudForge verification runbook

Use this runbook after installing or upgrading the CloudForge Helm release.

### 36.1 Confirm the context and namespace

```powershell
kubectl config current-context
kubectl get namespace cloudforge-system
```

Expected local context:

```text
kind-cloudforge
```

### 36.2 Validate and render the chart

```powershell
helm lint .\platform\charts\cloudforge
helm template cloudforge .\platform\charts\cloudforge --namespace cloudforge-system
```

### 36.3 Build and load the API image

```powershell
docker build -t cloudforge-api:latest ./backend
kind load docker-image cloudforge-api:latest --name cloudforge
docker exec cloudforge-control-plane crictl images | findstr cloudforge-api
```

### 36.4 Install or upgrade the release

```powershell
helm upgrade --install cloudforge .\platform\charts\cloudforge --namespace cloudforge-system --create-namespace
```

### 36.5 Wait for the API Deployment

```powershell
kubectl rollout status deployment/cloudforge-api -n cloudforge-system
kubectl get deployment -n cloudforge-system
kubectl get pods -n cloudforge-system -o wide
```

### 36.6 Check PostgreSQL and storage

```powershell
kubectl get statefulset -n cloudforge-system
kubectl get pods -n cloudforge-system -l component=postgres
kubectl get service cloudforge-postgres -n cloudforge-system
kubectl get pvc -n cloudforge-system
```

### 36.7 Check the API Service and Ingress

```powershell
kubectl get service cloudforge-api -n cloudforge-system
kubectl get endpointslice -n cloudforge-system -l kubernetes.io/service-name=cloudforge-api
kubectl get ingress -n cloudforge-system
kubectl describe ingress -n cloudforge-system
```

### 36.8 Test the HTTP endpoints from Windows

```powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/health
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/readyz
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/docs
```

Expected health response in the current development setup:

```json
{"status":"healthy","service":"cloudforge","version":"1.0.0"}
```

Expected readiness response shape:

```json
{"status":"ready","checks":{"database":"ok"}}
```

The `/docs` endpoint should return the FastAPI Swagger UI page when enabled.

### 36.9 What does `database: ok` prove?

The readiness handler was able to reach PostgreSQL and perform its database check, commonly a simple `SELECT 1`. This confirms the API-to-database connection path at the time of the request.

It does not prove that database backups work, that PostgreSQL is highly available, or that the system can withstand production traffic.

### 36.10 If the API Pod is not starting

```powershell
kubectl describe deployment cloudforge-api -n cloudforge-system
kubectl get pods -n cloudforge-system -l component=api
kubectl describe pod -n cloudforge-system <api-pod-name>
kubectl logs -n cloudforge-system <api-pod-name>
kubectl get events -n cloudforge-system --sort-by=.lastTimestamp
```

Common causes:

- `ImagePullBackOff`: image is not available to the kind node or the image name/tag is wrong.
- `CrashLoopBackOff`: application process starts and exits repeatedly; inspect logs and configuration.
- `CreateContainerConfigError`: referenced Secret, ConfigMap, or key may be missing.
- `Pending`: scheduling, quota, resource, or storage constraints may be blocking the Pod.
- `0/1 Ready`: readiness probe is failing or has not yet succeeded.

### 36.11 If PostgreSQL is not ready

```powershell
kubectl describe statefulset cloudforge-postgres -n cloudforge-system
kubectl get pods -n cloudforge-system -l component=postgres
kubectl logs -n cloudforge-system cloudforge-postgres-0
kubectl get pvc -n cloudforge-system
kubectl describe pvc -n cloudforge-system data-cloudforge-postgres-0
```

Check the Secret keys, database environment variables, volume mount, PVC binding, image availability, and `pg_isready` probe.

------------------------------------------------------------------------

## 37. D3 preview: Argo CD and observability (planned next checkpoint)

The next learning checkpoint is intended to introduce GitOps and observability. These are planned topics, not proof that Argo CD, Prometheus, Grafana, or ServiceMonitor resources have already been installed in the current cluster.

### 37.1 GitOps idea

With imperative deployment, a person or pipeline directly changes the cluster. With GitOps, Git stores the desired configuration and a controller continuously compares the Git state with the live cluster.

```text
Developer changes Kubernetes chart/config
                 |
                 v
             Git commit
                 |
                 v
             Git repository
                 |
                 v
               Argo CD
                 |
                 | compares desired and live state
                 v
          Kubernetes API server
                 |
                 v
        Kubernetes controllers reconcile
                 |
                 v
       Workloads converge to Git state
```

Argo CD is the GitOps controller in the planned D3 work. The exact repository path and Application/ApplicationSet structure should be recorded after the implementation is completed.

### 37.2 Prometheus

Prometheus collects time-series metrics by scraping configured endpoints. Applications expose metrics, and Prometheus periodically retrieves them.

For CloudForge, metrics may include request rate, error rate, request latency, process health, and infrastructure metrics. The actual metrics endpoint and scrape configuration must be verified in the project before treating a metric as available.

### 37.3 ServiceMonitor

A ServiceMonitor is a custom resource provided by the Prometheus Operator ecosystem. It describes how Prometheus should discover and scrape a Kubernetes Service. It is not a built-in Kubernetes resource in a cluster that has not installed the relevant CRDs/operator.

A ServiceMonitor alone does not create application metrics. The application must expose a metrics endpoint, a Service must select the Pod, and Prometheus must be configured to discover the ServiceMonitor.

### 37.4 Grafana

Grafana visualizes metrics from data sources such as Prometheus. A dashboard is only useful when the underlying data is being collected correctly.

The planned CloudForge observability goal is to show signals such as requests per second, p95 latency, and error ratio per environment. These should be marked complete only after Prometheus scraping and Grafana queries have been tested with real data.

### 37.5 Planned D3 learning sequence

1. Understand the GitOps reconciliation model.
2. Install or configure Argo CD in the local cluster.
3. Create an Argo CD Application pointing to the intended Git path.
4. Observe initial sync and health status.
5. Change a chart value in Git and commit it.
6. Observe Argo CD detect and apply the change.
7. Install/configure the Prometheus stack.
8. Verify the application metrics endpoint.
9. Configure Service discovery/scraping, including ServiceMonitor if the installed stack supports it.
10. Add Grafana dashboards and validate queries with real traffic.

------------------------------------------------------------------------

## 38. Revision map: Kubernetes objects and the problem each solves

| Object | Main problem it solves | CloudForge connection |
|---|---|---|
| Namespace | Organizes namespaced resources | `cloudforge-system`, `cf-sample-app` |
| Pod | Runs one or more tightly coupled containers | FastAPI and PostgreSQL containers |
| ReplicaSet | Maintains a requested number of matching Pods | Created and managed by the API Deployment |
| Deployment | Manages stateless replicas and rollouts | CloudForge FastAPI API |
| StatefulSet | Stable Pod identity and per-Pod storage association | PostgreSQL |
| Service | Stable endpoint for changing Pod backends | API and PostgreSQL network endpoints |
| Ingress | Host/path routing rules | `cloudforge.localhost` route |
| IngressClass | Selects the controller for an Ingress | `nginx` |
| ConfigMap | Non-sensitive configuration | Log level and feature settings, if used |
| Secret | Sensitive configuration | PostgreSQL credentials and database URL |
| ServiceAccount | Pod identity for Kubernetes API access | CloudForge workload identity |
| Role / RoleBinding | Namespace-scoped API permissions | Tenant/controller least privilege |
| ResourceQuota | Aggregate namespace resource budget | Tenant limits |
| LimitRange | Per-container/Pod defaults and bounds | Tenant resource guardrails |
| NetworkPolicy | Pod network traffic rules | Tenant network isolation, once enforced by CNI |
| PVC | Request for persistent storage | PostgreSQL data claim |
| PV | Provisioned storage resource | Backing storage for PostgreSQL PVC |
| StorageClass | Dynamic storage provisioning configuration | Local kind storage provisioner |
| Startup probe | Detects completion of slow startup | API/database initialization |
| Readiness probe | Controls whether a Pod should receive traffic | API `/readyz`, PostgreSQL readiness |
| Liveness probe | Detects a stuck/unhealthy container for restart | API `/health`, PostgreSQL probe |
| Helm Chart | Packages Kubernetes resources | `platform/charts/cloudforge` |
| Helm Release | Tracks an installed chart revision | `cloudforge` release |
| Argo CD Application | GitOps-managed desired state (planned) | D3 GitOps checkpoint |
| ServiceMonitor | Prometheus Operator scrape discovery (planned) | D3 observability checkpoint |

------------------------------------------------------------------------

## 39. Interview-ready explanations

Use these explanations to practise describing the architecture without merely listing Kubernetes object names.

### 39.1 Explain how a Deployment works

"A Deployment declares the desired number and template of stateless Pods. It manages ReplicaSets, and each ReplicaSet maintains the requested number of matching Pods. When I update the Pod template, the Deployment creates a new ReplicaSet and performs a rollout. If a Pod disappears, the ReplicaSet replaces it."

### 39.2 Explain how a Service works

"A Service provides a stable virtual IP and DNS name for a group of Pods. It selects Pods by labels, and Kubernetes maintains EndpointSlices for the eligible backends. The clients connect to the Service rather than tracking individual Pod IP addresses, which can change when Pods are replaced."

### 39.3 Explain why PostgreSQL uses a StatefulSet

"PostgreSQL needs persistent data and a predictable workload identity. A StatefulSet gives the Pod a stable ordinal name and associates it with a persistent volume claim created from a volumeClaimTemplate. That helps the Pod recover with its data association after replacement. It does not, by itself, create PostgreSQL replication or high availability."

### 39.4 Explain how Ingress works

"The Ingress resource declares HTTP host and path rules and points to a Service backend. The Ingress Controller, in our case ingress-nginx, watches those resources and implements the routing. The Service then selects ready Pod endpoints."

### 39.5 Explain readiness versus liveness

"Readiness controls whether a Pod should receive traffic. If readiness fails, the Pod is removed from ready Service endpoints but is not restarted just for that reason. Liveness detects a container that should be restarted. Startup probes protect slow-starting applications by delaying the other probes until startup succeeds."

### 39.6 Explain tenant resource controls

"A ResourceQuota sets aggregate resource and object-count limits for a namespace. A LimitRange defines per-container or per-Pod defaults and bounds. Together they help prevent a tenant from consuming an unfair share of the cluster."

### 39.7 Explain tenant security boundaries

"Namespaces organize tenant resources, but a namespace alone is not a complete security boundary. RBAC controls Kubernetes API permissions, NetworkPolicy controls Pod network traffic when supported by the CNI, and admission controls can reject unsafe workloads. Secrets must also be protected with access controls and appropriate encryption."

### 39.8 Explain the CloudForge request path

"A Windows request reaches the kind node through the Docker host-port mapping. ingress-nginx matches the host and path from the Ingress resource, forwards to the API Service, and the Service sends traffic to a ready FastAPI Pod. When `/readyz` checks PostgreSQL, the API resolves the database Service through cluster DNS and sends the query to the PostgreSQL Pod."

------------------------------------------------------------------------

## 40. Final learning checklist

Use this checklist to decide whether you understand the concepts, not just whether you have copied the commands.

### Cluster foundation

- [ ] I can explain why kind needs Docker Desktop's Linux engine.
- [ ] I can explain the role of kubeconfig and the `kind-cloudforge` context.
- [ ] I can identify the API server, etcd, scheduler, controller manager, kubelet, and CoreDNS responsibilities.
- [ ] I can distinguish a transient startup state from a persistent failure using events and descriptions.

### Workloads

- [ ] I can explain why a Pod is not the same as a container.
- [ ] I can explain the Deployment → ReplicaSet → Pod ownership chain.
- [ ] I can explain how a ReplicaSet replaces a deleted Pod.
- [ ] I can explain why API workloads normally use Deployments.
- [ ] I can explain why PostgreSQL benefits from StatefulSet identity and persistent claims.
- [ ] I understand that a one-replica StatefulSet is not database high availability.

### Networking

- [ ] I can explain how labels and selectors connect Services to Pods.
- [ ] I can explain why Pod IPs are not stable application endpoints.
- [ ] I can explain ClusterIP, NodePort, LoadBalancer, and ExternalName at a high level.
- [ ] I can distinguish an Ingress resource from an Ingress Controller.
- [ ] I can trace the CloudForge request from Windows through ingress-nginx to FastAPI.
- [ ] I can explain why the request host must match `cloudforge.localhost`.

### Configuration and security

- [ ] I can distinguish ConfigMap from Secret.
- [ ] I understand that Base64 is not encryption.
- [ ] I can explain ServiceAccount identity versus RBAC permissions.
- [ ] I can explain why namespaces alone do not provide complete tenant isolation.
- [ ] I understand the CNI requirement for NetworkPolicy enforcement.

### Storage and reliability

- [ ] I can distinguish PV, PVC, and StorageClass.
- [ ] I can explain how StatefulSet volumeClaimTemplates create per-Pod claims.
- [ ] I understand that persistence is not the same as backup.
- [ ] I can distinguish startup, readiness, and liveness probes.
- [ ] I can explain why `/health` and `/readyz` have different purposes.

### Helm and platform workflow

- [ ] I can explain Chart.yaml, values.yaml, templates, and `_helpers.tpl`.
- [ ] I can run `helm lint` and `helm template` before installing.
- [ ] I can explain the difference between a Helm release and the Kubernetes resources it manages.
- [ ] I can identify the CloudForge chart files responsible for API, database, Service, Secret, ServiceAccount, and Ingress resources.
- [ ] I can distinguish implemented local-cluster resources from planned D3 GitOps/observability work.

------------------------------------------------------------------------

## 41. One-minute end-to-end summary

The first part of Note 3 prepared the local CloudForge Kubernetes environment on Windows. Docker Desktop provides the engine that kind uses to run Kubernetes node containers. The `cloudforge` kind cluster is selected through the `kind-cloudforge` kubeconfig context. The cluster contains Kubernetes control-plane components, networking, DNS, and local storage provisioning. We installed ingress-nginx and verified that a request to localhost reached NGINX, even though it returned a default 404 because no matching application Ingress existed at that checkpoint.

The next layer is workload orchestration. A Pod runs containers. A ReplicaSet maintains a number of matching Pods. A Deployment manages ReplicaSets and supports rollout and rollback for stateless workloads such as the CloudForge FastAPI API. A StatefulSet gives stateful workloads such as PostgreSQL stable ordinal identity and a stable association with persistent volume claims. It does not automatically create database replication or high availability.

Networking is built from labels, selectors, Services, and Ingress. Labels identify Pods. A Service selects matching Pods and provides a stable ClusterIP and DNS name. An Ingress resource declares host/path rules that point to a Service. ingress-nginx is the controller that implements those rules. The CloudForge request path is Windows curl → Docker host-port mapping → kind node → ingress-nginx → Ingress rule → API Service → ready FastAPI Pod. The API reaches PostgreSQL through the database Service name, not a hardcoded Pod IP.

Configuration is separated from images using ConfigMaps and Secrets. Secrets are sensitive configuration, but Base64 is not encryption. ServiceAccounts provide workload identity, while RBAC grants API permissions. ResourceQuota limits aggregate namespace consumption, LimitRange defines per-container or per-Pod defaults and bounds, and NetworkPolicy can restrict Pod traffic only when the CNI actually enforces it. Persistent storage is requested through a PVC, bound to a PV, and provisioned through a StorageClass. Startup, readiness, and liveness probes distinguish initialization, traffic eligibility, and restart-worthy failure.

Helm packages the CloudForge resources in `platform/charts/cloudforge`. The chart's values configure the API, PostgreSQL, storage, and Ingress. The release is installed into `cloudforge-system`. The next planned checkpoint adds GitOps with Argo CD and observability with Prometheus and Grafana. Those future capabilities should be marked complete only after they are installed, configured, and verified.

**The central idea:** Kubernetes is not just a way to start containers. It is a declarative control system for workload lifecycle, networking, storage, configuration, identity, resource governance, and recovery. CloudForge uses those primitives to turn a FastAPI service and PostgreSQL database into a repeatable platform deployment.
