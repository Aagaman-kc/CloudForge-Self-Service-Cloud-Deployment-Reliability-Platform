# Note 4 — ArgoCD, Private GitHub Repository & GitOps
# Project: CloudForge
# Environment: Windows PowerShell + Docker Desktop + kind
# Kubernetes context: kind-cloudforge

# ============================================================
# 1. WHAT WE ARE BUILDING
# ============================================================

In D1 and D2, we deployed CloudForge using Docker, Kubernetes and Helm.

Now we are introducing ArgoCD.

ArgoCD is a GitOps continuous delivery tool for Kubernetes.

Instead of manually running Helm or kubectl every time we want to
update an application, we store the desired deployment configuration
in Git.

ArgoCD continuously compares:

- What Git says should be running.
- What is actually running inside Kubernetes.

If they differ, ArgoCD can synchronize the cluster with Git.

Our architecture:

GitHub Repository
       |
       | ArgoCD reads Git
       v
    ArgoCD
       |
       | Renders Helm charts
       v
 Kubernetes Cluster
       |
       +---- cloudforge-system
       |       +---- FastAPI Deployment
       |       +---- PostgreSQL StatefulSet
       |       +---- Services
       |       +---- Ingress
       |
       +---- cf-sample-app
               +---- Sample Application

The important idea:

Git becomes the source of truth for deployment configuration.

# ============================================================
# 2. UNDERSTAND THE IMPORTANT ARGOCD COMPONENTS
# ============================================================

When ArgoCD is installed, several components run inside Kubernetes.

| Component | Responsibility |
|---|---|
| argocd-server | Provides the API and web dashboard |
| argocd-repo-server | Connects to Git and renders Helm/Kustomize manifests |
| argocd-application-controller | Compares Git with Kubernetes and manages synchronization |
| argocd-applicationset-controller | Generates Applications from ApplicationSet definitions |
| argocd-dex-server | Provides identity integration |
| argocd-redis | Caches application-related data |
| argocd-notifications-controller | Handles application notifications |

Think of them this way:

- Server: interface through which users interact.
- Repo server: reads and prepares deployment configuration.
- Application controller: makes sure Kubernetes matches the desired configuration.

# ============================================================
# 3. VERIFY THE KUBERNETES CONTEXT
# ============================================================

Before installing anything, verify that kubectl is communicating
with the intended cluster.

PowerShell:

kubectl config current-context

Expected:

kind-cloudforge

If the wrong context is selected:

kubectl config use-context kind-cloudforge

Check the cluster:

kubectl get nodes

Why does this matter?

You might have multiple Kubernetes clusters configured on your computer.

Running commands against the wrong context can install or modify
resources in the wrong cluster.

# ============================================================
# 4. INSTALL ARGOCD
# ============================================================

## 4.1 Create the namespace

kubectl create namespace argocd

A namespace separates ArgoCD's resources from application resources.

For example:

- argocd: ArgoCD itself.
- cloudforge-system: CloudForge platform.
- cf-sample-app: Sample tenant application.

## 4.2 Install ArgoCD

Apply the official installation manifest:

kubectl apply -n argocd -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml

This creates ArgoCD Kubernetes resources, including:

- Deployments
- Services
- RBAC resources
- Custom Resource Definitions (CRDs)

A CRD extends Kubernetes with a new resource type.

ArgoCD introduces resources such as:

- Application
- AppProject
- ApplicationSet

Once installed, Kubernetes understands these additional resource types.

## 4.3 Verify installation

kubectl get pods -n argocd

Wait until the ArgoCD pods are ready.

Check Deployments:

kubectl get deployments -n argocd

Check the Application CRD:

kubectl get crd applications.argoproj.io

If the CRD is missing, Kubernetes cannot create ArgoCD Application
resources yet.

# ============================================================
# 5. ACCESS THE ARGOCD DASHBOARD
# ============================================================

ArgoCD's server is normally exposed internally through a Kubernetes Service.

For local development, use port-forwarding:

kubectl port-forward -n argocd svc/argocd-server 8080:443

Keep this terminal open.

Open:

https://localhost:8080

## 5.1 Retrieve the initial admin password

kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | ForEach-Object {
    [System.Text.Encoding]::UTF8.GetString(
        [System.Convert]::FromBase64String($_)
    )
}

Login:

Username: admin
Password: output from the command

The initial password is stored in a Kubernetes Secret.

Do not commit it to Git or share it in screenshots.

# ============================================================
# 6. EXPOSE ARGOCD THROUGH INGRESS
# ============================================================

Port-forwarding is useful for development, but we also configured
an Ingress.

An Ingress routes HTTP/HTTPS traffic to Kubernetes Services.

Our intended address:

https://argocd.localhost

Create:

platform/argocd/ingress.yaml

YAML:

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

Now open:

https://argocd.localhost

The browser may show a certificate warning because this is a local
development environment.

If the hostname or Ingress does not work, use port-forwarding instead.

## Why did we apply this manually?

This is called the bootstrapping problem.

ArgoCD cannot manage its own Ingress before ArgoCD has been installed
and configured.

Therefore, we apply this initial resource manually.

Later, we can manage more of the ArgoCD configuration through GitOps.

# ============================================================
# 7. INSTALL THE ARGOCD CLI ON WINDOWS
# ============================================================

The ArgoCD CLI allows us to interact with the ArgoCD server from PowerShell.

We initially tried:

argocd version

PowerShell returned:

argocd: The term 'argocd' is not recognized

This happened because the CLI was not installed or available in PATH.

Chocolatey and the attempted winget package lookup did not work.

We downloaded the Windows executable directly from the official GitHub release.

## 7.1 Download the latest release

$version = (Invoke-RestMethod https://api.github.com/repos/argoproj/argo-cd/releases/latest).tag_name

$url = "https://github.com/argoproj/argo-cd/releases/download/$version/argocd-windows-amd64.exe"

New-Item -ItemType Directory -Force "$env:USERPROFILE\bin" | Out-Null

Invoke-WebRequest -Uri $url -OutFile "$env:USERPROFILE\bin\argocd.exe"

## 7.2 Add the directory to PATH

$userPath = [Environment]::GetEnvironmentVariable("Path", "User")

[Environment]::SetEnvironmentVariable(
    "Path",
    "$userPath;$env:USERPROFILE\bin",
    "User"
)

$env:Path += ";$env:USERPROFILE\bin"

Verify:

argocd version --client

Our observed result:

argocd: v3.6.2
Platform: windows/amd64

Remember:

- kubectl communicates with Kubernetes.
- argocd communicates with the ArgoCD API.
- Installing the CLI does not install ArgoCD inside Kubernetes.

# ============================================================
# 8. CONNECT ARGOCD TO A PRIVATE GITHUB REPOSITORY
# ============================================================

This was one of the most important parts of our setup.

Our repository:

https://github.com/Aagaman-kc/CloudForge-Self-Service-Cloud-Deployment-Reliability-Platform.git

A public repository can be read without authentication.

A private repository requires credentials.

ArgoCD needs permission to read the repository so that it can:

1. Fetch the Git repository.
2. Find the requested branch.
3. Read the Helm chart.
4. Render Kubernetes manifests.
5. Synchronize the cluster.

## 8.1 Why the first CLI command failed

We initially ran:

argocd repo add <REPOSITORY_URL>

The CLI returned:

Argo CD server address unspecified

The CLI did not know which ArgoCD server to contact.

The CLI must log in first or receive the server address.

Example:

argocd login localhost:8080 --username admin --password <ADMIN_PASSWORD> --insecure

Alternatively:

argocd repo add <REPOSITORY_URL> --server localhost:8080

However, we eventually used a Kubernetes Secret instead.

That is the method we used for the private repository.

## 8.2 Understand the GitHub Personal Access Token

A Personal Access Token (PAT) is an authentication credential.

It allows ArgoCD to authenticate to GitHub.

For a fine-grained GitHub token, configure:

- Access to the specific repository.
- Contents: Read permission.
- Metadata: Read permission.

We also encountered an authorization error:

failed to list refs: authorization failed:
Write access to repository not granted

This was a GitHub authentication/authorization problem.

The error appeared even though we had created a PAT.

The important lesson:

A token existing does not automatically mean that it has the permissions
or authentication format required by the Git client.

We switched to a classic PAT with repository access to resolve the
authentication issue.

For a classic PAT, the private repository access requires the appropriate
repo scope.

Use the minimum permissions necessary and follow your organization's
security policy.

## 8.3 Create the Kubernetes Secret

Instead of placing the token inside an Application YAML file,
we stored the credentials in a Kubernetes Secret.

Secret name:

private-repo-creds

Namespace:

argocd

The Secret contains:

- type: git
- url: repository URL
- username: GitHub username
- password: Personal Access Token

The important label is:

argocd.argoproj.io/secret-type=repository

This label tells ArgoCD that the Secret contains repository credentials.

## 8.4 Create or update the Secret securely

PowerShell:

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

kubectl -n argocd label secret private-repo-creds argocd.argoproj.io/secret-type=repository --overwrite

What happened?

1. Read-Host securely prompts for the PAT.
2. The token is converted to a string for the Kubernetes command.
3. The old Secret is removed if it exists.
4. A new Secret is created.
5. The required ArgoCD label is attached.

Important:

The token is still present temporarily in the PowerShell variable.
Clear it after use:

Remove-Variable PAT
Remove-Variable PATPlain

This does not guarantee secure erasure from process memory or command
history, but it reduces accidental exposure.

Never print the Secret's YAML when it contains a real credential.

## 8.5 Verify the Secret label

kubectl -n argocd get secret private-repo-creds -o jsonpath='{.metadata.labels}'

Expected:

{"argocd.argoproj.io/secret-type":"repository"}

Do not use:

kubectl get secret private-repo-creds -n argocd -o yaml

to inspect a real credential.

The password field is Base64-encoded, not encrypted.

# ============================================================
# 9. UNDERSTAND THE GITOPS DIRECTORY STRUCTURE
# ============================================================

Our repository uses this general structure:

CloudForge/
|
+-- platform/
|   +-- charts/
|   |   +-- cloudforge/
|   |   +-- sample-app/
|   |
|   +-- argocd/
|       +-- ingress.yaml
|
+-- gitops/
    |
    +-- argocd/
    |   +-- cloudforge-production.yaml
    |   +-- sample-app-production.yaml
    |
    +-- envs/
        |
        +-- production/
            +-- cloudforge-values.yaml
            +-- sample-app-values.yaml

What is the purpose of each directory?

platform/charts/

Contains the Helm charts.

gitops/argocd/

Contains ArgoCD Application definitions.

gitops/envs/

Contains environment-specific Helm values.

Why separate them?

The Helm chart describes how the application is deployed.

The environment values describe how that application should be configured
for a particular environment.

The ArgoCD Application connects Git to the Kubernetes cluster.

This separation becomes especially useful when we introduce staging
and production.

# ============================================================
# 10. UNDERSTAND AN ARGOCD APPLICATION
# ============================================================

An ArgoCD Application is a Kubernetes custom resource.

It tells ArgoCD:

- Which Git repository to read.
- Which branch to follow.
- Which directory contains the deployment configuration.
- Which Kubernetes cluster to deploy into.
- Which namespace to use.
- How synchronization should work.

Example:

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

Understand the important fields:

apiVersion

Identifies the ArgoCD Application API version.

kind: Application

Tells Kubernetes that this is an ArgoCD Application resource.

metadata.name

The name of the Application inside ArgoCD.

metadata.namespace

ArgoCD Applications are stored in the argocd namespace.

project: default

Uses the default ArgoCD AppProject.

repoURL

The GitHub repository ArgoCD reads.

targetRevision: main

Tells ArgoCD to track the main branch.

path

The directory containing the Helm chart.

helm.valueFiles

The environment-specific values file used to customize the chart.

destination.server

https://kubernetes.default.svc means the Kubernetes cluster where
ArgoCD itself is running.

destination.namespace

The namespace where the application will be deployed.

CreateNamespace=true

Allows ArgoCD to create the destination namespace if it does not exist.

## 10.1 Understand automated synchronization

automated:

  prune: true
  selfHeal: true

These two options are important.

prune: true

If a resource is removed from Git, ArgoCD can remove that resource
from Kubernetes during synchronization.

selfHeal: true

If somebody manually changes a managed resource in Kubernetes,
ArgoCD can detect the difference and restore the Git-defined state.

Example:

Git says:

replicas: 2

Someone manually runs:

kubectl scale deployment cloudforge-production-api --replicas=5

With selfHeal enabled, ArgoCD can restore the replica count to 2.

This is the GitOps reconciliation process.

Important:

Prune and selfHeal are powerful.

Use them carefully, especially with databases and persistent resources.

Always understand which resources are managed before enabling automated
deletion.

# ============================================================
# 11. WHY WE REMOVED THE OLD HELM RELEASES
# ============================================================

Initially, CloudForge and the sample application were installed using Helm.

We then wanted ArgoCD to become their deployment manager.

The old releases were removed:

helm uninstall cloudforge -n cloudforge-system

helm uninstall sample-app -n cf-sample-app

Why?

We wanted to avoid having two different deployment workflows managing
the same application resources.

Before deleting the releases, we needed to preserve important data.

We checked the PostgreSQL PVC:

kubectl get pvc -n cloudforge-system

Expected:

data-cloudforge-postgres-0   Bound

The PVC stores persistent database data.

Deleting a Helm release does not necessarily delete the PVC.
Its retention depends on the resource configuration and storage behavior.

Always verify the PVC before and after changing deployment ownership.

Important:

Do not delete the namespaces just to transfer management to ArgoCD.

ArgoCD can deploy into existing namespaces.

Also, do not assume that removing a Helm release automatically makes
every resource safe to delete. Inspect the actual resources and ownership.

# ============================================================
# 12. APPLY THE ARGOCD APPLICATIONS
# ============================================================

Once the Application YAML files were committed and pushed to GitHub,
we applied them to Kubernetes.

Command:

kubectl apply -f gitops/argocd/

Our observed output:

application.argoproj.io/cloudforge-production created

application.argoproj.io/sample-app-production created

This means Kubernetes accepted the Application resources.

It does not yet prove that ArgoCD successfully fetched Git or deployed
the applications.

# ============================================================
# 13. UNDERSTAND ARGOCD SYNC AND HEALTH STATUS
# ============================================================

We checked:

kubectl get applications -n argocd -w

Our observed output initially showed:

NAME                    SYNC STATUS   HEALTH STATUS
cloudforge-production   Unknown       Healthy
sample-app-production   Unknown       Healthy

What do these statuses mean?

## Sync Status

Synced

The resources in Kubernetes match the desired configuration from Git.

OutOfSync

The actual Kubernetes resources differ from the desired Git state.

Unknown

ArgoCD cannot currently determine the synchronization status.

This can happen when it cannot fetch the repository or render the
configuration, among other problems.

## Health Status

Healthy

The resources ArgoCD evaluates are healthy.

Progressing

Resources are still being created or becoming ready.

Degraded

One or more resources are unhealthy.

Missing

Expected resources have not been created.

Important distinction:

Sync status and health status are different.

An application can be Healthy but OutOfSync.

For example, a manually changed Deployment may still have healthy Pods,
even though it no longer matches Git.

Our initial Unknown + Healthy result was not proof that GitOps was working.

We needed to investigate the repository connection.

# ============================================================
# 14. TROUBLESHOOTING THE PRIVATE REPOSITORY
# ============================================================

The main issue we encountered was:

failed to list refs: authorization failed:
Write access to repository not granted

This meant ArgoCD was having trouble accessing GitHub.

We investigated:

1. Whether the repository URL was correct.
2. Whether the GitHub token had sufficient permissions.
3. Whether the Kubernetes Secret existed.
4. Whether the Secret had the correct ArgoCD label.
5. Whether ArgoCD's repo-server could fetch the repository.

## 14.1 Inspect the repository Secret label

kubectl -n argocd get secret private-repo-creds -o jsonpath='{.metadata.labels}'

Expected:

{"argocd.argoproj.io/secret-type":"repository"}

## 14.2 Inspect repo-server logs

kubectl logs -n argocd deployment/argocd-repo-server --tail=30

Filter useful messages in PowerShell:

kubectl logs -n argocd deployment/argocd-repo-server --tail=30 | Select-String -Pattern "github|repo|error"

The repo-server is responsible for fetching Git and rendering the chart.

Possible errors:

401 Unauthorized

Authentication failed.

403 Forbidden

The authenticated identity does not have sufficient permission.

Repository not found

The URL may be incorrect, or the private repository may not be accessible
with the supplied credentials.

Unable to resolve refs/heads/main

The branch may not exist, or GitHub access may have failed.

Values file not found

The values file path in the Application YAML may be incorrect.

## 14.3 Force ArgoCD to refresh

ArgoCD can cache repository failures.

After updating credentials, request a hard refresh.

kubectl -n argocd annotate application cloudforge-production argocd.argoproj.io/refresh=hard --overwrite

kubectl -n argocd annotate application sample-app-production argocd.argoproj.io/refresh=hard --overwrite

What does hard refresh mean?

It tells ArgoCD to refresh the Application and bypass cached
repository information.

Then watch:

kubectl get applications -n argocd -w

## 14.4 Restart repo-server if necessary

If credentials are correct but the repo-server appears stuck:

kubectl -n argocd rollout restart deployment argocd-repo-server

Check rollout:

kubectl rollout status deployment/argocd-repo-server -n argocd

Then request another hard refresh.

Do not restart components randomly. First inspect the logs and
Application conditions.

## 14.5 Inspect Application details

kubectl describe application cloudforge-production -n argocd

For a shorter output:

kubectl describe application cloudforge-production -n argocd | Select-Object -Last 30

Look for:

- Conditions
- Events
- Repository errors
- Helm rendering errors
- Missing values files

The Application's status and conditions usually provide more useful
information than repeatedly running kubectl get applications.

# ============================================================
# 15. WHAT WE LEARNED FROM THE PRIVATE REPOSITORY ISSUE
# ============================================================

The private repository issue taught us several important concepts.

1. A private GitHub repository requires authentication.

2. ArgoCD needs repository credentials before it can fetch Git content.

3. A Kubernetes Secret can store repository credentials.

4. The label argocd.argoproj.io/secret-type=repository tells ArgoCD
   that the Secret contains repository authentication information.

5. The repo-server performs Git operations and Helm rendering.

6. A successful kubectl apply of an Application does not mean that
   the application has been deployed.

7. ArgoCD's Sync status and Health status represent different things.

8. A hard refresh can make ArgoCD retry repository access.

9. Logs and Application conditions are essential debugging tools.

This is real GitOps troubleshooting, not just installing a tool.

# ============================================================
# 16. CHECK WHAT IS ACTUALLY RUNNING
# ============================================================

Do not rely only on ArgoCD's dashboard.

Verify the Kubernetes resources directly.

CloudForge:

kubectl get pods -n cloudforge-system

Sample application:

kubectl get pods -n cf-sample-app

Deployments:

kubectl get deployments -n cloudforge-system

Persistent storage:

kubectl get pvc -n cloudforge-system

Applications:

kubectl get applications -n argocd

These commands help distinguish between:

- ArgoCD reporting a problem.
- A resource actually failing in Kubernetes.
- A repository connection failure.
- An application that has not finished starting.

# ============================================================
# 17. VERIFY THE DEPLOYED APPLICATIONS
# ============================================================

Once ArgoCD successfully fetches Git and synchronizes the Applications,
verify the endpoints.

## CloudForge health endpoint

curl.exe --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/health

Expected example:

{"status":"healthy","service":"cloudforge","version":"1.0.0"}

## CloudForge readiness endpoint

curl.exe --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/readyz

Expected example:

{"status":"ready","checks":{"database":"ok"}}

Health and readiness are different:

/health

Checks whether the application is running.

/readyz

Checks whether the application is ready to serve traffic.
In our case, this also checks the database connection.

## Sample application

curl.exe --resolve sample-app.localhost:80:127.0.0.1 http://sample-app.localhost/

Expected example:

{"service":"sample-app","message":"hello from cloudforge"}

The --resolve option tells curl to resolve the hostname to
127.0.0.1 for this request.

This is useful for testing local Ingress routing without modifying
the Windows hosts file.

# ============================================================
# 18. UNDERSTAND THE DEPLOYMENT NAME DIFFERENCE
# ============================================================

We initially tried:

kubectl scale deployment cloudforge-api -n cloudforge-system --replicas=1

It failed:

deployments.apps "cloudforge-api" not found

Why?

The actual Deployment created by the production Helm chart was:

cloudforge-production-api

We discovered the real name by listing the resources:

kubectl get pods -n cloudforge-system -l component=api

Observed Pods:

cloudforge-production-api-847ff95697-qfhv5
cloudforge-production-api-847ff95697-r5gfz

Then:

kubectl get deployment cloudforge-production-api -n cloudforge-system

Observed:

NAME                        READY   UP-TO-DATE   AVAILABLE
cloudforge-production-api   2/2     2            2

Later, we observed:

cloudforge-production-api   3/3     3            3

Important lesson:

Never assume the Deployment name.

Helm charts often generate names using release names and helper templates.

Find the actual name first:

kubectl get deployments -n cloudforge-system

Then scale the correct Deployment:

kubectl scale deployment cloudforge-production-api -n cloudforge-system --replicas=1

However, if ArgoCD has selfHeal enabled and Git specifies another replica
count, ArgoCD may restore the Git-defined value.

For a persistent change, update the Helm values file in Git rather
than manually scaling the Deployment.

# ============================================================
# 19. UNDERSTAND THE COMPLETE GITOPS WORKFLOW
# ============================================================

The workflow now looks like this:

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
                  ArgoCD detects change
                         |
                         v
                   Repo server
                         |
                         v
                Reads Helm chart and values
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

The important difference from our earlier workflow:

Earlier:

Developer -> Helm command -> Kubernetes

Now:

Developer -> Git -> ArgoCD -> Kubernetes

This is the main idea behind GitOps.

# ============================================================
# 20. IMPORTANT GITOPS TERMS
# ============================================================

GitOps

A way of managing infrastructure and application deployments using
declarative configuration stored in Git.

Declarative configuration

Describes the desired state, not every individual step needed to reach it.

Reconciliation

The process of comparing actual state with desired state and correcting
differences.

Application

An ArgoCD resource that defines the source repository and deployment
destination.

Sync

The process of applying the desired configuration from Git to Kubernetes.

Synced

The actual resources match the desired configuration.

OutOfSync

The actual resources differ from the desired configuration.

Self-heal

ArgoCD automatically corrects manual changes that conflict with Git.

Prune

ArgoCD deletes managed resources that have been removed from Git.

Repo-server

The component that fetches repository content and renders manifests.

CRD

A Custom Resource Definition that adds a new resource type to Kubernetes.

PAT

A Personal Access Token used to authenticate to GitHub.

# ============================================================
# 21. SECURITY LESSONS
# ============================================================

We learned some important security practices while connecting the
private GitHub repository.

## Never commit tokens to Git

Do not place a GitHub PAT inside:

- Application YAML
- Helm values
- GitHub repository files
- Documentation
- Screenshots

Use Kubernetes Secrets or an appropriate external secret-management
solution.

## Base64 is not encryption

A Kubernetes Secret's data is commonly represented using Base64.

Anyone who obtains the encoded value can decode it.

Therefore, Base64 does not protect a credential.

## Do not expose Secret YAML

Avoid:

kubectl get secret private-repo-creds -n argocd -o yaml

This can expose the encoded token.

## Revoke exposed tokens

If a token has appeared in shared terminal output, logs, screenshots
or chat history:

1. Open GitHub token settings.
2. Revoke the exposed token.
3. Generate a replacement with the minimum required permissions.
4. Update the Kubernetes Secret.
5. Refresh the ArgoCD Applications.

Previously exposed tokens should not be reused.

## Production considerations

For a real production cluster, also consider:

- Encryption at rest for Kubernetes Secrets.
- External secret managers.
- Least-privilege GitHub permissions.
- ArgoCD RBAC.
- Secure TLS configuration.
- Credential rotation.
- Audit logging.

# ============================================================
# 22. TROUBLESHOOTING QUICK REFERENCE
# ============================================================

| Problem | Likely cause | What to check |
|---|---|---|
| argocd command not recognized | CLI missing from PATH | Install CLI and verify PATH |
| ArgoCD server address unspecified | CLI not logged in | argocd login |
| Application CRD missing | ArgoCD CRD not installed | kubectl get crd |
| Repository authorization failed | Invalid or insufficient PAT | Token permissions and Secret |
| Repository not found | Wrong URL or inaccessible private repo | repoURL and credentials |
| Application Unknown | Comparison or repository failure | describe application |
| Values file not found | Incorrect values file path | Application Helm configuration |
| Deployment not found | Incorrect Deployment name | kubectl get deployments |
| Application OutOfSync | Git and cluster differ | Inspect Application diff |
| Pods not Ready | Application or dependency problem | kubectl describe pod and logs |
| Ingress returns 404 | No matching Ingress rule or host | kubectl get ingress |

Useful commands:

kubectl get applications -n argocd

kubectl describe application cloudforge-production -n argocd

kubectl logs -n argocd deployment/argocd-repo-server --tail=30

kubectl get pods -n argocd

kubectl get deployments -n cloudforge-system

kubectl get pods -n cloudforge-system

kubectl get pvc -n cloudforge-system

# ============================================================
# 23. WHAT WE HAVE ACCOMPLISHED
# ============================================================

During this ArgoCD learning session, we:

1. Installed ArgoCD into our kind cluster.

2. Learned about ArgoCD's internal components.

3. Verified ArgoCD's Kubernetes resources and CRDs.

4. Accessed the ArgoCD dashboard using port-forwarding.

5. Exposed the dashboard through an Ingress.

6. Installed the ArgoCD CLI on Windows.

7. Learned how the CLI connects to the ArgoCD server.

8. Connected ArgoCD to a private GitHub repository.

9. Created a Kubernetes Secret for repository credentials.

10. Learned why the repository Secret needs the ArgoCD label.

11. Investigated GitHub PAT authentication errors.

12. Learned how to inspect repo-server logs.

13. Learned how to force an ArgoCD hard refresh.

14. Created ArgoCD Application resources.

15. Connected Helm charts to GitOps configuration.

16. Learned automated synchronization, pruning and self-healing.

17. Removed the old Helm releases before transferring deployment
    management to ArgoCD.

18. Verified Kubernetes resources and persistent storage.

19. Investigated why a Deployment name differed from our assumption.

20. Practiced debugging actual GitOps issues.

These are important practical DevOps and Kubernetes skills.

# ============================================================
# 24. FINAL MENTAL MODEL
# ============================================================

Remember these three responsibilities:

GitHub:

Stores the desired deployment configuration.

ArgoCD:

Continuously compares Git with Kubernetes and synchronizes changes.

Kubernetes:

Runs the actual application workloads.

In one sentence:

Git defines what should run, ArgoCD makes Kubernetes match Git,
and Kubernetes runs the application.

That is GitOps.

# ============================================================
# 25. NEXT LEARNING STEPS
# ============================================================

After confirming that both Applications are Synced and Healthy,
continue with the next CloudForge milestones:

1. Verify CloudForge and sample-app endpoints.
2. Demonstrate GitOps by changing a Helm value in Git.
3. Watch ArgoCD detect and synchronize the change.
4. Introduce staging and production branches.
5. Create separate ArgoCD Applications for each environment.
6. Add environment-specific Helm values.
7. Introduce Prometheus for metrics collection.
8. Introduce Grafana for monitoring and dashboards.

The next major concept is:

A developer changes Git -> ArgoCD detects the change ->
Kubernetes updates automatically.

That is the practical demonstration of GitOps.