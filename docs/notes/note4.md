# CloudForge --- Argo CD & GitOps

**Learning note:** Private GitHub repository, Helm, Argo CD
Applications, and Kubernetes reconciliation\
**Environment:** Windows PowerShell · Docker Desktop · kind\
**Kubernetes context:** `kind-cloudforge`\
**Repository:**
`https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git`

------------------------------------------------------------------------

## 1. The goal: move from manual deployments to GitOps

In the earlier CloudForge milestones, we deployed workloads using
Docker, Kubernetes, and Helm. In this milestone, Argo CD becomes the
deployment controller.

Without GitOps, the workflow is typically:

``` text
Developer -> helm/kubectl command -> Kubernetes
```

With GitOps, the workflow becomes:

``` text
Developer -> Git commit/push -> GitHub -> Argo CD -> Kubernetes
```

Git stores the **desired state**: the configuration that should be
running. Argo CD continuously compares that desired state with the live
resources in Kubernetes. When they differ, Argo CD reports the
difference and---when synchronization is configured---can bring the
cluster back into line with Git.

### CloudForge architecture

``` text
Private GitHub repository
        |
        | Argo CD reads repository
        v
   Argo CD
        |
        | repo-server fetches Git and renders Helm
        v
 Kubernetes API server
        |
        +---- cloudforge-system
        |       +---- FastAPI Deployment
        |       +---- PostgreSQL StatefulSet
        |       +---- Services
        |       +---- Ingress
        |
        +---- cf-sample-app
                +---- Sample application
```

**Mental model:** Git declares what should exist; Argo CD compares and
reconciles; Kubernetes runs the workloads.

------------------------------------------------------------------------

## 2. Argo CD concepts and components

Argo CD is a Kubernetes continuous-delivery tool designed around GitOps.
It is itself installed into a Kubernetes cluster, in our case the
`argocd` namespace.

  ------------------------------------------------------------------------
  Component                            Responsibility
  ------------------------------------ -----------------------------------
  `argocd-server`                      API server and web dashboard;
                                       clients and the CLI communicate
                                       with it

  `argocd-repo-server`                 Fetches repository content and
                                       generates manifests from Helm,
                                       Kustomize, or plain YAML

  `argocd-application-controller`      Watches Application resources,
                                       compares desired and live state,
                                       and coordinates sync

  `argocd-applicationset-controller`   Generates Applications from
                                       ApplicationSet definitions

  `argocd-dex-server`                  Identity integration in
                                       installations configured to use Dex

  `argocd-redis`                       Caching used by Argo CD

  `argocd-notifications-controller`    Sends configured application
                                       notifications
  ------------------------------------------------------------------------

A useful way to remember the main three:

-   **Server:** the interface/API.
-   **Repo server:** obtains and renders the desired configuration.
-   **Application controller:** compares Git-rendered state with the
    cluster and coordinates reconciliation.

### Important Kubernetes terms

-   **CRD (CustomResourceDefinition):** extends the Kubernetes API with
    a new resource type.
-   **Application:** an Argo CD custom resource that describes a source
    and a destination.
-   **AppProject:** defines logical grouping and boundaries for
    Applications.
-   **ApplicationSet:** generates multiple Applications from templates
    and generators.

------------------------------------------------------------------------

## 3. Confirm the correct Kubernetes cluster

Before installing or changing anything, make sure `kubectl` is targeting
the intended cluster.

Run in PowerShell:

``` powershell
kubectl config current-context
```

Expected:

``` text
kind-cloudforge
```

If necessary:

``` powershell
kubectl config use-context kind-cloudforge
kubectl get nodes
```

**Why this matters:** a workstation may have several Kubernetes
contexts. Applying a manifest to the wrong context can create or modify
resources in an unintended cluster.

------------------------------------------------------------------------

## 4. Install Argo CD

### 4.1 Create its namespace

``` powershell
kubectl create namespace argocd
```

Namespaces keep groups of Kubernetes resources logically separated:

-   `argocd` --- Argo CD control-plane resources.
-   `cloudforge-system` --- CloudForge platform resources.
-   `cf-sample-app` --- sample application resources.

### 4.2 Apply the official installation manifest

``` powershell
kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
```

This installs Argo CD resources such as Deployments, Services, RBAC
resources, and CRDs.

### 4.3 Verify the installation

``` powershell
kubectl get pods -n argocd
kubectl get deployments -n argocd
kubectl get crd applications.argoproj.io
```

Wait for the Argo CD Pods to become Ready. The
`applications.argoproj.io` CRD must exist before Kubernetes can accept
Argo CD `Application` resources.

------------------------------------------------------------------------

## 5. Open the Argo CD dashboard

For local development, port-forward the Argo CD server:

``` powershell
kubectl port-forward -n argocd svc/argocd-server 8080:443
```

Keep this terminal running, then open:

``` text
https://localhost:8080
```

### Retrieve the initial admin password

``` powershell
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" |
    ForEach-Object {
        [System.Text.Encoding]::UTF8.GetString(
            [System.Convert]::FromBase64String($_)
        )
    }
```

Sign in with:

-   **Username:** `admin`
-   **Password:** the value printed by the command

The initial password is stored in a Kubernetes Secret. Do not commit it
to Git, paste it into documentation, or expose it in screenshots. Follow
your environment's guidance for changing/removing the initial credential
after setup.

------------------------------------------------------------------------

## 6. Expose the dashboard with an Ingress

Port-forwarding is convenient for local access. We also configured an
Ingress with the intended hostname:

``` text
https://argocd.localhost
```

### YAML file 1 --- `platform/argocd/ingress.yaml`

``` yaml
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
```

### Understand this Ingress manifest

  -----------------------------------------------------------------------
  Field                               Meaning
  ----------------------------------- -----------------------------------
  `apiVersion`                        Uses the Kubernetes networking API
                                      for Ingress resources

  `kind: Ingress`                     Declares that this manifest creates
                                      an Ingress

  `metadata.name`                     Names this resource `argocd-server`

  `metadata.namespace`                Creates it in the `argocd`
                                      namespace

  `backend-protocol: "HTTPS"`         Tells the NGINX Ingress controller
                                      to communicate with the backend
                                      using HTTPS

  `ssl-redirect: "true"`              Requests HTTPS redirection from the
                                      NGINX Ingress controller

  `ingressClassName: nginx`           Selects the NGINX Ingress
                                      controller

  `host`                              Matches requests for
                                      `argocd.localhost`

  `path: /` + `Prefix`                Routes requests under `/`

  `service.name`                      Sends traffic to the
                                      `argocd-server` Service

  `service.port.number: 443`          Uses port 443 on that Service
  -----------------------------------------------------------------------

Apply it:

``` powershell
kubectl apply -f platform/argocd/ingress.yaml
kubectl get ingress -n argocd
```

Then try `https://argocd.localhost`. A local certificate warning may
appear depending on the local TLS setup. If the Ingress hostname or
controller is not configured correctly, continue using port-forwarding.

**Why was this applied manually? --- Bootstrapping:** Argo CD cannot
manage its own initial Ingress before Argo CD is installed and able to
read its configuration. We therefore create this initial access resource
manually. Later, Argo CD configuration can itself be managed through
GitOps.

------------------------------------------------------------------------

## 7. Install the Argo CD CLI on Windows

The CLI is a client for the Argo CD API. It is separate from the Argo CD
server running in Kubernetes.

We initially saw:

``` text
argocd: The term 'argocd' is not recognized
```

That means PowerShell could not find the executable (it may not have
been installed, or its directory may not be in `PATH`).

The installation approach used in this environment was to download the
Windows executable from the official GitHub release:

``` powershell
$version = (Invoke-RestMethod https://api.github.com/repos/argoproj/argo-cd/releases/latest).tag_name
$url = "https://github.com/argoproj/argo-cd/releases/download/$version/argocd-windows-amd64.exe"

New-Item -ItemType Directory -Force "$env:USERPROFILE\bin" | Out-Null
Invoke-WebRequest -Uri $url -OutFile "$env:USERPROFILE\bin\argocd.exe"
```

Add the directory to the user PATH:

``` powershell
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")

[Environment]::SetEnvironmentVariable(
    "Path",
    "$userPath;$env:USERPROFILE\bin",
    "User"
)

# Also update PATH in the current PowerShell session:
$env:Path += ";$env:USERPROFILE\bin"
```

Verify:

``` powershell
argocd version --client
```

The observed client version in this session was `v3.6.2` on
`windows/amd64`. Your installed version may differ.

Remember:

-   `kubectl` communicates with the Kubernetes API.
-   `argocd` communicates with the Argo CD API.
-   Installing the CLI does **not** install Argo CD into Kubernetes.

------------------------------------------------------------------------

## 8. Give Argo CD read access to the private GitHub repository

Argo CD must be able to read the repository before it can fetch the
branch, locate the chart, render manifests, or synchronize resources.

Repository:

``` text
https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git
```

### 8.1 Why the first CLI attempt failed

The initial command was:

``` powershell
argocd repo add <REPOSITORY_URL>
```

It failed with:

``` text
Argo CD server address unspecified
```

The CLI did not know which Argo CD API server to contact. Log in first:

``` powershell
argocd login localhost:8080 --username admin --password <ADMIN_PASSWORD> --insecure
```

The `--insecure` option skips normal certificate verification; it may be
used in a local test environment, but should not be treated as a
production TLS configuration.

The alternative is to specify the server on the repository command. In
this setup, we ultimately used a Kubernetes Secret to register the
repository credentials.

### 8.2 Understand the GitHub Personal Access Token

A Personal Access Token (PAT) is a credential that allows Argo CD to
authenticate to GitHub.

For a fine-grained token, grant access to the intended repository and
the read permissions required to read repository contents and metadata.
In our troubleshooting, a token existed but GitHub returned:

``` text
failed to list refs: authorization failed:
Write access to repository not granted
```

The important lesson is that **creating a token is not the same as
granting it the correct repository access**. We switched to a classic
PAT with the appropriate `repo` scope to resolve the issue in this
setup. Use the least privilege supported by your organization's policy;
do not assume every token type or scope is interchangeable.

### 8.3 The repository Secret: what it does

We created a Kubernetes Secret named `private-repo-creds` in the
`argocd` namespace. It contains:

-   `type: git` --- identifies the credential as Git repository
    authentication.
-   `url` --- the repository URL to which the credential applies.
-   `username` --- the GitHub username.
-   `password` --- the PAT.

The important label is:

``` text
argocd.argoproj.io/secret-type=repository
```

That label tells Argo CD that this Secret represents repository
credentials.

### YAML file 2 --- conceptual form of `private-repo-creds`

The Secret was created with PowerShell rather than committed as a YAML
file. This is the equivalent manifest shape for understanding its
fields. **Do not put a real PAT in this file or commit it to Git.** The
placeholder below is not a working credential.

``` yaml
apiVersion: v1
kind: Secret
metadata:
  name: private-repo-creds
  namespace: argocd
  labels:
    argocd.argoproj.io/secret-type: repository
type: Opaque
stringData:
  type: git
  url: https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git
  username: Aagaman-kc
  password: REPLACE_WITH_A_SECRET_TOKEN
```

`stringData` is a convenient input field: Kubernetes converts its values
into the Secret's stored `data` representation. It does not make the
values encrypted in Git or protect a committed token.

### 8.4 Create or update the Secret securely from PowerShell

This is the method used in our setup:

``` powershell
$PAT = Read-Host -Prompt "Paste your new GitHub classic PAT" -AsSecureString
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

Remove-Variable PAT
Remove-Variable PATPlain
```

What each step does:

1.  `Read-Host -AsSecureString` prompts for the token without ordinary
    plaintext console echo.
2.  The token is converted to a plaintext string because the Kubernetes
    command needs to pass it as a value.
3.  The previous Secret is deleted if it exists.
4.  `kubectl create secret ... --dry-run=client -o yaml` generates a
    Secret manifest without immediately creating it.
5.  The pipeline sends that manifest to `kubectl apply`.
6.  The Argo CD repository label is attached.
7.  The PowerShell variables are removed to reduce accidental exposure.

Removing variables does **not** guarantee secure erasure from process
memory, shell history, or every logging surface. Avoid echoing the
token, and rotate it if exposed.

### 8.5 Verify the Secret without printing its credential

``` powershell
kubectl -n argocd get secret private-repo-creds -o jsonpath='{.metadata.labels}'
```

Expected label:

``` json
{"argocd.argoproj.io/secret-type":"repository"}
```

Avoid printing the Secret's full YAML. Kubernetes Secret values are
commonly Base64-encoded; **Base64 is encoding, not encryption**.

------------------------------------------------------------------------

## 9. Understand the repository layout

The relevant layout in our repository is:

``` text
CloudForge/
├── platform/
│   ├── charts/
│   │   ├── cloudforge/
│   │   └── sample-app/
│   └── argocd/
│       └── ingress.yaml
│
└── gitops/
    ├── argocd/
    │   ├── cloudforge-production.yaml
    │   └── sample-app-production.yaml
    │
    └── envs/
        └── production/
            ├── cloudforge-values.yaml
            └── sample-app-values.yaml
```

Each directory has a different responsibility:

  -----------------------------------------------------------------------
  Location                            Responsibility
  ----------------------------------- -----------------------------------
  `platform/charts/`                  Helm chart templates and chart
                                      metadata: how each application is
                                      rendered into Kubernetes resources

  `gitops/argocd/`                    Argo CD Application resources:
                                      which repository, revision, chart
                                      path, values file, and destination
                                      to use

  `gitops/envs/`                      Environment-specific Helm values:
                                      how a chart is configured for a
                                      particular environment

  `platform/argocd/`                  Initial Argo CD platform
                                      configuration, including the
                                      dashboard Ingress
  -----------------------------------------------------------------------

This separation is valuable because the same chart can be reused with
different values for development, staging, or production.

------------------------------------------------------------------------

## 10. The four YAML resources to understand

The four YAML examples are separated below. They do not all serve the
same purpose:

1.  `ingress.yaml` exposes the Argo CD dashboard.
2.  `private-repo-creds` gives Argo CD authenticated read access to
    GitHub.
3.  `cloudforge-production.yaml` tells Argo CD how to deploy CloudForge.
4.  `sample-app-production.yaml` tells Argo CD how to deploy the sample
    app.

The first three are based on configuration recorded in this learning
session. The source note records the sample application's file name and
chart/value-file layout, but does **not** include the actual contents of
`sample-app-production.yaml`. Therefore, YAML file 4 below is a clearly
marked parallel example based on the CloudForge Application pattern.
Confirm its chart path and values-file path against the actual
repository before applying it.

### YAML file 1 --- `platform/argocd/ingress.yaml`

See Section 6. This is a Kubernetes `Ingress`, not an Argo CD
`Application`. It controls how browser traffic reaches the Argo CD
server Service.

### YAML file 2 --- `private-repo-creds` Secret

See Section 8.3. This is a Kubernetes `Secret`, not an Argo CD
`Application`. It supplies repository authentication to Argo CD. The
actual setup created it through PowerShell, so keep the PAT out of
source control.

### YAML file 3 --- `gitops/argocd/cloudforge-production.yaml`

``` yaml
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
```

### YAML file 4 --- `gitops/argocd/sample-app-production.yaml`

**Illustrative pattern --- verify against the real repository before
applying.** The original note confirms the file name,
`platform/charts/sample-app` chart directory,
`gitops/envs/production/sample-app-values.yaml` values file, and
`cf-sample-app` namespace, but it does not show the complete manifest.

``` yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: sample-app-production
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: default

  source:
    repoURL: https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git
    targetRevision: main
    path: platform/charts/sample-app
    helm:
      valueFiles:
        - ../../../gitops/envs/production/sample-app-values.yaml

  destination:
    server: https://kubernetes.default.svc
    namespace: cf-sample-app

  syncPolicy:
    automated:
      prune: true
      selfHeal: true
    syncOptions:
      - CreateNamespace=true
```

### Deep explanation: understand the CloudForge Application field by field

An Argo CD `Application` is a Kubernetes custom resource. It is a
deployment instruction for Argo CD: it identifies the source of the
desired configuration and where that configuration should be applied.

#### A. Resource identity

``` yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: cloudforge-production
  namespace: argocd
```

-   `apiVersion` selects the Argo CD Application API.
-   `kind: Application` tells Kubernetes this is an Argo CD custom
    resource.
-   `metadata.name` is the Application's name in Argo CD.
-   `metadata.namespace: argocd` stores the Application object in the
    namespace where this Argo CD installation watches Applications.

Notice the distinction: the Application object lives in `argocd`, while
the application workloads are deployed into `cloudforge-system`.

#### B. Finalizer

``` yaml
finalizers:
  - resources-finalizer.argocd.argoproj.io
```

A finalizer lets Argo CD perform its configured cleanup behavior when
the Application resource is deleted. With this resource finalizer,
deleting the Application can also delete resources managed by that
Application. Treat Application deletion as potentially destructive,
especially when persistent data is involved.

#### C. Project

``` yaml
spec:
  project: default
```

An AppProject groups Applications and can restrict which repositories,
destinations, and resource kinds they may use. This example uses the
built-in `default` project. More controlled environments should define
an appropriately restricted AppProject rather than assuming the default
project is the desired long-term security boundary.

#### D. Source: where desired configuration comes from

``` yaml
source:
  repoURL: https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git
  targetRevision: main
  path: platform/charts/cloudforge
```

-   `repoURL` identifies the Git repository.
-   `targetRevision: main` tells Argo CD which branch, tag, or commit to
    follow. Here it follows `main`.
-   `path` identifies the directory inside the repository that contains
    the Helm chart.

Argo CD does not deploy "the whole GitHub repository." It reads the
configured source and renders the chart at the specified path.

#### E. Helm values: how this environment customizes the chart

``` yaml
helm:
  valueFiles:
    - ../../../gitops/envs/production/cloudforge-values.yaml
```

The chart contains reusable templates. The values file supplies
configuration for this deployment, such as image settings, replica
counts, service settings, or other chart-defined values.

The relative path is evaluated in relation to the chart source path.
Verify the path in the actual repository; a wrong path can produce a
values-file-not-found or manifest-generation error.

**Important distinction:**

-   Helm chart = reusable deployment template.
-   Helm values = configuration supplied to that template.
-   Argo CD Application = tells Argo CD which chart and values to
    render, and where to deploy the result.

#### F. Destination: where resources should go

``` yaml
destination:
  server: https://kubernetes.default.svc
  namespace: cloudforge-system
```

-   `server: https://kubernetes.default.svc` points to the Kubernetes
    API server for the cluster in which Argo CD is running (the
    in-cluster destination).
-   `namespace: cloudforge-system` is the target namespace for
    namespaced resources rendered by this Application.

The Application object itself remains in `argocd`; the CloudForge
workload resources are sent to `cloudforge-system`.

#### G. Sync policy: how Argo CD should reconcile

``` yaml
syncPolicy:
  automated:
    prune: true
    selfHeal: true
  syncOptions:
    - CreateNamespace=true
```

**Automated sync** allows Argo CD to apply changes from the configured
Git source without requiring a person to press Sync for every detected
change.

**`prune: true`** allows Argo CD to delete managed resources that were
removed from the desired configuration in Git when a sync occurs. This
is useful for removing obsolete resources, but it can be dangerous if
applied carelessly.

**`selfHeal: true`** allows Argo CD to correct live changes that drift
from the Git-defined desired state. For example, if Git declares two
replicas and someone manually scales the Deployment to five, Argo CD can
restore the Git-defined value.

**`CreateNamespace=true`** tells Argo CD to create the destination
namespace if it does not already exist.

Prune and self-heal are powerful. Review resource ownership and
persistence carefully---especially for databases, PVCs, and other
stateful resources---before enabling automated deletion or
reconciliation.

------------------------------------------------------------------------

## 11. Why the old Helm releases were removed

CloudForge and the sample app had originally been installed with Helm:

``` powershell
helm uninstall cloudforge -n cloudforge-system
helm uninstall sample-app -n cf-sample-app
```

We removed the previous Helm releases as part of transferring deployment
management to Argo CD. The goal was to avoid two independent deployment
workflows trying to manage the same application resources.

### Protect persistent data first

Before uninstalling, inspect the database PVC:

``` powershell
kubectl get pvc -n cloudforge-system
```

The recorded PVC was:

``` text
data-cloudforge-postgres-0   Bound
```

A PVC stores persistent data. Whether a PVC survives a Helm uninstall
depends on how the chart and storage resources are configured. Never
assume it will survive: inspect the actual resources and retention
behavior before removing a release.

Also:

-   Do not delete namespaces merely to transfer management to Argo CD.
-   Argo CD can deploy into an existing namespace.
-   Do not assume uninstalling a Helm release makes every resource safe
    to delete.
-   Verify the PVC and database data before and after changing
    deployment ownership.

------------------------------------------------------------------------

## 12. Create the Argo CD Applications

After the Application manifests are committed and pushed to GitHub,
apply the Application resources to the cluster:

``` powershell
kubectl apply -f gitops/argocd/
```

The observed output was:

``` text
application.argoproj.io/cloudforge-production created
application.argoproj.io/sample-app-production created
```

This confirms that Kubernetes accepted the Application objects. It does
**not** prove that Argo CD successfully authenticated to GitHub,
rendered the Helm charts, or deployed the workloads.

That distinction is fundamental:

-   `kubectl apply` created the Argo CD instructions.
-   Argo CD still has to process those instructions.

------------------------------------------------------------------------

## 13. Read Sync status and Health status correctly

Watch the Applications:

``` powershell
kubectl get applications -n argocd -w
```

The initial observed output was:

``` text
NAME                    SYNC STATUS   HEALTH STATUS
cloudforge-production   Unknown       Healthy
sample-app-production   Unknown       Healthy
```

Sync and Health describe different dimensions.

### Sync status

  -----------------------------------------------------------------------
  Status                              Meaning
  ----------------------------------- -----------------------------------
  `Synced`                            The live resources match the
                                      desired configuration rendered from
                                      Git

  `OutOfSync`                         The live resources differ from the
                                      desired configuration

  `Unknown`                           Argo CD cannot currently determine
                                      the comparison/sync status
  -----------------------------------------------------------------------

### Health status

  Status          Meaning
  --------------- -----------------------------------------------------
  `Healthy`       Resources evaluated by Argo CD are healthy
  `Progressing`   Resources are still being created or becoming ready
  `Degraded`      One or more resources are unhealthy
  `Missing`       An expected resource is missing

An Application can be Healthy but OutOfSync. For example, a Deployment
may have healthy Pods while its replica count differs from the value
declared in Git.

Our initial `Unknown` + `Healthy` result did not prove that GitOps was
working. We still needed to verify repository access and manifest
generation.

------------------------------------------------------------------------

## 14. Troubleshoot private repository access

The main error was:

``` text
failed to list refs: authorization failed:
Write access to repository not granted
```

This indicated that Argo CD could not successfully access the Git
repository. Investigate systematically rather than repeatedly changing
settings at random.

### 14.1 Check the repository Secret label

``` powershell
kubectl -n argocd get secret private-repo-creds -o jsonpath='{.metadata.labels}'
```

Expected:

``` json
{"argocd.argoproj.io/secret-type":"repository"}
```

### 14.2 Inspect repo-server logs

The repo-server fetches Git content and renders Helm manifests:

``` powershell
kubectl logs -n argocd deployment/argocd-repo-server --tail=30
```

Filter relevant lines in PowerShell:

``` powershell
kubectl logs -n argocd deployment/argocd-repo-server --tail=30 |
    Select-String -Pattern "github|repo|error"
```

Common clues:

  -----------------------------------------------------------------------
  Error or symptom                    What it can indicate
  ----------------------------------- -----------------------------------
  `401 Unauthorized`                  Authentication failed or
                                      credentials were not accepted

  `403 Forbidden`                     Authenticated identity lacks
                                      required permission

  Repository not found                URL may be wrong, or the private
                                      repository is not accessible to the
                                      token

  Unable to resolve `refs/heads/main` Branch may not exist, or GitHub
                                      access failed

  Values file not found               `helm.valueFiles` path may be
                                      incorrect
  -----------------------------------------------------------------------

### 14.3 Inspect Application conditions and events

``` powershell
kubectl describe application cloudforge-production -n argocd
```

For a shorter view:

``` powershell
kubectl describe application cloudforge-production -n argocd |
    Select-Object -Last 30
```

Look for:

-   Conditions and events.
-   Repository authentication or authorization errors.
-   Helm rendering errors.
-   Missing chart or values files.

The Application's conditions often explain the failure more clearly than
the summary table from `kubectl get applications`.

### 14.4 Request a hard refresh after changing credentials

``` powershell
kubectl -n argocd annotate application cloudforge-production `
    argocd.argoproj.io/refresh=hard --overwrite

kubectl -n argocd annotate application sample-app-production `
    argocd.argoproj.io/refresh=hard --overwrite
```

A hard refresh asks Argo CD to refresh the Application and bypass cached
repository information. Then watch the status again:

``` powershell
kubectl get applications -n argocd -w
```

### 14.5 Restart repo-server only if needed

If credentials are correct but the repo-server appears stuck, a restart
may be appropriate after checking logs and Application conditions:

``` powershell
kubectl -n argocd rollout restart deployment argocd-repo-server
kubectl rollout status deployment/argocd-repo-server -n argocd
```

Then request another hard refresh. Do not restart components without
first gathering evidence.

------------------------------------------------------------------------

## 15. Verify the actual Kubernetes resources

Do not rely only on the Argo CD dashboard. Inspect the cluster directly:

``` powershell
# Argo CD Applications
kubectl get applications -n argocd

# CloudForge
kubectl get pods -n cloudforge-system
kubectl get deployments -n cloudforge-system
kubectl get pvc -n cloudforge-system

# Sample application
kubectl get pods -n cf-sample-app
```

These checks help separate different kinds of problems:

-   Argo CD cannot fetch or render Git.
-   Argo CD has a sync difference.
-   A Kubernetes resource exists but is unhealthy.
-   Pods are still starting.
-   Persistent storage is not bound.

------------------------------------------------------------------------

## 16. Verify application endpoints

Once the Applications have synchronized and the workloads are ready,
test the endpoints.

### CloudForge health endpoint

``` powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
    http://cloudforge.localhost/health
```

Recorded example response:

``` json
{"status":"healthy","service":"cloudforge","version":"1.0.0"}
```

### CloudForge readiness endpoint

``` powershell
curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
    http://cloudforge.localhost/readyz
```

Recorded example response:

``` json
{"status":"ready","checks":{"database":"ok"}}
```

`/health` indicates whether the application is running. `/readyz`
indicates whether it is ready to serve traffic; in our example it also
checks the database connection.

### Sample application

``` powershell
curl.exe --resolve sample-app.localhost:80:127.0.0.1 `
    http://sample-app.localhost/
```

Recorded example response:

``` json
{"service":"sample-app","message":"hello from cloudforge"}
```

The `--resolve` option tells `curl` to resolve the specified hostname to
`127.0.0.1` for this request. It is useful for testing local Ingress
host routing without editing the Windows hosts file.

------------------------------------------------------------------------

## 17. Understand the Deployment name difference

We initially tried:

``` powershell
kubectl scale deployment cloudforge-api -n cloudforge-system --replicas=1
```

Kubernetes returned:

``` text
deployments.apps "cloudforge-api" not found
```

The actual Deployment name created by the production Helm chart was:

``` text
cloudforge-production-api
```

We found it by listing the resources:

``` powershell
kubectl get pods -n cloudforge-system -l component=api
kubectl get deployments -n cloudforge-system
```

The observed Deployment was `cloudforge-production-api`, initially with
`2/2` Pods Ready and later `3/3`.

The lesson: do not guess resource names. Helm charts often construct
names using the Helm release name and helper templates. Query Kubernetes
for the actual name.

If you manually scale a Deployment while Argo CD has `selfHeal: true`,
Argo CD may restore the replica count declared in Git. For a lasting
change, update the relevant Helm values file in Git and let Argo CD
reconcile it.

------------------------------------------------------------------------

## 18. The complete GitOps reconciliation loop

``` text
Developer changes application or deployment configuration
                         |
                         v
                    Git commit
                         |
                         v
                     Git push
                         |
                         v
                 GitHub repository
                         |
                         v
                Argo CD detects change
                         |
                         v
                   Repo server
                         |
                         v
             Reads chart and Helm values
                         |
                         v
              Application controller
                         |
                         v
                Kubernetes API server
                         |
                         v
                Kubernetes resources
                         |
                         v
                 Application running
```

The important change is not merely that Argo CD can deploy a chart. It
is that Git becomes the reviewed, version-controlled source of desired
deployment state, and Argo CD continuously works to reconcile the
cluster with it.

------------------------------------------------------------------------

## 19. Essential GitOps vocabulary

  -----------------------------------------------------------------------
  Term                                Meaning
  ----------------------------------- -----------------------------------
  GitOps                              Managing application and
                                      infrastructure state using
                                      declarative configuration stored in
                                      Git

  Declarative configuration           Describes the desired result rather
                                      than every imperative step

  Reconciliation                      Comparing actual state with desired
                                      state and correcting differences

  Application                         Argo CD resource connecting a
                                      source repository/path to a
                                      destination

  Sync                                Applying the desired configuration
                                      to the destination cluster

  Synced                              Live resources match the desired
                                      rendered configuration

  OutOfSync                           Live resources differ from the
                                      desired rendered configuration

  Self-heal                           Automatically correcting live drift
                                      from the Git-defined state

  Prune                               Deleting managed resources that are
                                      no longer present in the desired
                                      configuration, during sync

  Repo server                         Fetches repository content and
                                      renders deployment manifests

  CRD                                 Kubernetes API extension that
                                      defines a custom resource type

  PAT                                 Personal Access Token used to
                                      authenticate to GitHub
  -----------------------------------------------------------------------

------------------------------------------------------------------------

## 20. Security lessons

### Never commit tokens

Do not put a GitHub PAT in:

-   Application YAML.
-   Helm values.
-   Git repository files.
-   Documentation.
-   Screenshots or shared terminal output.

Use Kubernetes Secrets or an appropriate external secret-management
solution.

### Base64 is not encryption

Kubernetes Secret `data` values are commonly Base64-encoded. Anyone who
obtains the encoded value can decode it. Use appropriate cluster
security controls, including encryption at rest where supported.

### Avoid printing Secret manifests

Do not casually run commands that print the complete credential-bearing
Secret, such as:

``` powershell
kubectl get secret private-repo-creds -n argocd -o yaml
```

Prefer checking metadata and labels without revealing the password.

### Rotate exposed credentials

If a token appears in shared terminal output, logs, screenshots, source
control, or chat history:

1.  Revoke the exposed token in GitHub.
2.  Generate a replacement with the minimum required permissions.
3.  Update the Kubernetes Secret.
4.  Request an Argo CD hard refresh.
5.  Confirm repository access is restored.

Do not continue using a token that has been exposed.

### Production considerations

For a production cluster, consider:

-   Encryption at rest for Kubernetes Secrets.
-   External secret managers.
-   Least-privilege GitHub permissions.
-   Argo CD RBAC and restricted AppProjects.
-   Proper TLS configuration.
-   Credential rotation.
-   Audit logging.
-   Careful review of automated prune and self-heal behavior.

------------------------------------------------------------------------

## 21. Troubleshooting quick reference

  --------------------------------------------------------------------------------------------
  Problem                 Likely cause            First checks
  ----------------------- ----------------------- --------------------------------------------
  `argocd` command not    CLI missing or not in   Install CLI; inspect PATH; run
  recognized              PATH                    `argocd version --client`

  Argo CD server address  CLI has no server       Log in with `argocd login` or specify the
  unspecified             target/session          server

  Application CRD missing Argo CD CRDs not        `kubectl get crd applications.argoproj.io`
                          installed/ready         

  Repository              Invalid token or        Token permissions, Secret fields, Secret
  authorization failed    insufficient repository label
                          access                  

  Repository not found    Wrong URL or token      Check `repoURL` and credentials
                          cannot access private   
                          repository              

  Application status is   Comparison or           `kubectl describe application ...` and
  Unknown                 repository-generation   repo-server logs
                          failure                 

  Values file not found   Incorrect Helm values   Check `helm.valueFiles` relative to the
                          path                    chart path

  Deployment not found    Assumed the wrong       `kubectl get deployments -n <namespace>`
                          generated name          

  Application OutOfSync   Git and live resources  Inspect the Application diff and source
                          differ                  values

  Pods not Ready          Workload,               `kubectl describe pod` and container logs
                          configuration, image,   
                          or dependency problem   

  Ingress returns 404     Host/path rule or       `kubectl get ingress` and inspect controller
                          Ingress controller      setup
                          issue                   
  --------------------------------------------------------------------------------------------

### Useful command collection

``` powershell
kubectl get applications -n argocd
kubectl describe application cloudforge-production -n argocd
kubectl logs -n argocd deployment/argocd-repo-server --tail=30
kubectl get pods -n argocd

kubectl get deployments -n cloudforge-system
kubectl get pods -n cloudforge-system
kubectl get pvc -n cloudforge-system
kubectl get pods -n cf-sample-app
```

------------------------------------------------------------------------

## 22. What we accomplished

During this milestone, we:

1.  Installed Argo CD into the kind cluster.
2.  Learned the responsibilities of its main components.
3.  Verified its Kubernetes resources and CRDs.
4.  Accessed the dashboard using port-forwarding.
5.  Exposed the dashboard through an Ingress.
6.  Installed the Argo CD CLI on Windows.
7.  Learned how the CLI connects to the Argo CD API.
8.  Connected Argo CD to a private GitHub repository.
9.  Created a Kubernetes Secret for repository credentials.
10. Learned why the repository Secret needs the Argo CD label.
11. Investigated GitHub PAT authentication and authorization errors.
12. Inspected repo-server logs and Application conditions.
13. Used a hard refresh to retry repository access.
14. Created Argo CD Application resources.
15. Connected Helm charts to environment-specific GitOps values.
16. Learned automated sync, pruning, and self-healing.
17. Removed old Helm releases as part of transferring deployment
    management.
18. Checked persistent storage before changing release ownership.
19. Verified Kubernetes resources and application endpoints.
20. Investigated why the generated Deployment name differed from our
    assumption.
21. Practiced diagnosing real GitOps problems.

------------------------------------------------------------------------

## 23. Final mental model

Keep the responsibilities separate:

-   **GitHub:** stores the desired deployment configuration and its
    history.
-   **Argo CD:** reads Git, renders the desired manifests, compares them
    with the cluster, and synchronizes according to policy.
-   **Kubernetes:** accepts the resources and runs the application
    workloads.

In one sentence:

> Git defines what should run, Argo CD works to make Kubernetes match
> Git, and Kubernetes runs the application.

That is GitOps.

------------------------------------------------------------------------

## 24. Next learning steps

After confirming both Applications are `Synced` and `Healthy`:

1.  Verify the CloudForge and sample-app endpoints.
2.  Demonstrate GitOps by changing a Helm value in Git.
3.  Watch Argo CD detect and synchronize the change.
4.  Introduce staging and production environments.
5.  Create separate Applications for each environment.
6.  Maintain environment-specific Helm values.
7.  Add Prometheus for metrics collection.
8.  Add Grafana for monitoring and dashboards.

**The next practical exercise:** change a deployment value in Git, push
the commit, and observe Argo CD detect the difference and update
Kubernetes without manually running `helm upgrade`.
