# NOTE 3 — CLOUDFORGE: DEPLOYING THE PLATFORM TO KUBERNETES WITH HELM
#
# Project: CloudForge
# Environment: Windows + PowerShell + Docker Desktop + kind + kubectl + Helm
# Project path: C:\projects\CloudForge
#
# Goal:
# Deploy the CloudForge API and PostgreSQL database inside Kubernetes.
#
# By the end of this checkpoint:
#   1. We will understand Helm charts.
#   2. We will create the CloudForge Helm chart.
#   3. We will deploy PostgreSQL using a StatefulSet.
#   4. We will deploy the FastAPI application using a Deployment.
#   5. We will connect the API to PostgreSQL using Kubernetes DNS.
#   6. We will expose the API through ingress-nginx.
#   7. We will verify that the entire system works.
#
# IMPORTANT:
# The commands in this note are PowerShell commands, not Linux Bash.
# We use PowerShell because the development environment is Windows.
# The note itself is written in Markdown.


# ============================================================
# 1. UNDERSTANDING WHAT WE ARE BUILDING
# ============================================================

# Previously:
#
# CloudForge API       -> Docker Compose
# PostgreSQL           -> Docker Compose
# Sample application   -> Kubernetes
#
# Now:
#
# CloudForge API       -> Kubernetes
# PostgreSQL           -> Kubernetes
# Sample application   -> Kubernetes
#
# We are moving the CloudForge platform itself into Kubernetes.


# OUR TARGET ARCHITECTURE
#
#                    Browser / curl
#                          |
#                          |
#                 cloudforge.localhost
#                          |
#                          v
#                  ingress-nginx
#                          |
#                          v
#                 cloudforge-api Service
#                          |
#                          v
#                  CloudForge API Pod
#                    FastAPI :8000
#                          |
#                          |
#                 CF_DATABASE_URL
#                          |
#                          v
#               cloudforge-postgres Service
#                          |
#                          v
#                 PostgreSQL StatefulSet
#                          |
#                          v
#                   Persistent Volume
#
#
# IMPORTANT CONCEPT:
#
# Kubernetes Services provide stable network addresses.
#
# Pods can be destroyed and recreated. Their IP addresses can change.
# A Service gives other applications a stable name to connect to.
#
# Therefore, our API does not connect to a hardcoded Pod IP.
# It connects to:
#
#       cloudforge-postgres
#
# Kubernetes DNS resolves that name to the PostgreSQL Service.


# ============================================================
# 2. WHAT IS HELM?
# ============================================================

# Helm is a package manager for Kubernetes.
#
# Without Helm, we would manually maintain many Kubernetes YAML files:
#
#   - Deployment
#   - Service
#   - StatefulSet
#   - Secret
#   - Ingress
#   - ServiceAccount
#
# Helm groups these files into a package called a CHART.
#
# A Helm chart contains:
#
#   Chart.yaml       -> Chart information
#   values.yaml      -> Configuration values
#   templates/       -> Kubernetes YAML templates
#
# Think of it this way:
#
# Kubernetes YAML files = individual instructions
# Helm chart           = organized package of instructions
# Helm install         = deploy that package to Kubernetes
#
# A Helm chart makes deployments easier to configure, repeat,
# upgrade, and maintain.


# ============================================================
# 3. UNDERSTANDING THE TWO HELM CHARTS
# ============================================================

# CloudForge has two different charts:
#
# platform/charts/app-template/
#       Template for tenant applications.
#
# platform/charts/cloudforge/
#       Deploys the CloudForge control plane itself.
#
# These are different responsibilities.
#
# app-template:
#       Used to deploy applications managed by CloudForge.
#
# cloudforge:
#       Used to deploy CloudForge's own API and database.
#
# DO NOT MIX THEIR TEMPLATE FILES.
#
# For example:
#
# api-deployment.yaml belongs in cloudforge/templates/
# postgres-statefulset.yaml belongs in cloudforge/templates/
#
# They do not belong in app-template/templates/.


# ============================================================
# 4. REQUIRED CLOUD FORGE CHART DIRECTORY STRUCTURE
# ============================================================

# From:
#
# C:\projects\CloudForge
#
# The target structure is:
#
# platform/
#   charts/
#     app-template/
#       Chart.yaml
#       values.yaml
#       .helmignore
#       templates/
#         _helpers.tpl
#         deployment.yaml
#         ingress.yaml
#         limitrange.yaml
#         networkpolicy.yaml
#         resourcequota.yaml
#         service.yaml
#         serviceaccount.yaml
#
#     cloudforge/
#       Chart.yaml
#       values.yaml
#       .helmignore
#       templates/
#         _helpers.tpl
#         serviceaccount.yaml
#         postgres-secret.yaml
#         postgres-service.yaml
#         postgres-statefulset.yaml
#         api-deployment.yaml
#         api-service.yaml
#         ingress.yaml
#
#
# CLOUD FORGE CHART FILE COUNT:
#
# Root:
#   Chart.yaml
#   values.yaml
#   .helmignore
#
# Templates:
#   8 files
#
# Total:
#   11 files
#
# NOTE:
# _helpers.tpl must be inside templates/.
# This is important because Helm loads template files from that folder.


# ============================================================
# 5. CREATE THE CLOUD FORGE CHART DIRECTORIES
# ============================================================

# Open PowerShell.
#
# Go to the project root:

cd C:\projects\CloudForge

# Create the chart and templates directories:

New-Item -ItemType Directory -Force `
  platform\charts\cloudforge\templates

# Check the directory:

Get-ChildItem platform\charts

# You should see:
#
# app-template
# cloudforge


# ============================================================
# 6. FILE 1 — Chart.yaml
# ============================================================

# Location:
#
# platform/charts/cloudforge/Chart.yaml
#
# Purpose:
# This file tells Helm basic information about the chart.
#
# It identifies:
#   - Chart API version
#   - Chart name
#   - Description
#   - Chart version
#   - Application version
#
# CONTENT:

apiVersion: v2
name: cloudforge
description: CloudForge control plane — API, UI, and Postgres
type: application
version: 0.1.0
appVersion: "1.0.0"

# Explanation:
#
# version:
#   Version of the Helm chart.
#
# appVersion:
#   Version of the application being deployed.
#
# They are not necessarily the same.


# ============================================================
# 7. FILE 2 — values.yaml
# ============================================================

# Location:
#
# platform/charts/cloudforge/values.yaml
#
# Purpose:
# This file contains configurable values used by the templates.
#
# Instead of writing image names, ports, and resource limits
# directly into every template, we define them here.
#
# CONTENT:

api:
  image:
    repository: cloudforge-api
    tag: latest
    pullPolicy: IfNotPresent

  replicaCount: 1
  port: 8000

  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 500m
      memory: 256Mi

postgres:
  image: postgres:16-alpine
  database: cloudforge
  user: cloudforge
  password: cloudforge

  storage:
    size: 1Gi

  resources:
    requests:
      cpu: 100m
      memory: 128Mi
    limits:
      cpu: 500m
      memory: 512Mi

ingress:
  enabled: true
  className: nginx
  host: cloudforge.localhost

# UNDERSTANDING THE IMPORTANT VALUES:
#
# api.image.repository:
#   Name of the Docker image for the FastAPI application.
#
# api.image.tag:
#   Version/tag of the Docker image.
#
# api.replicaCount:
#   Number of API Pod replicas.
#
# api.port:
#   Port on which the FastAPI application listens.
#
# postgres.image:
#   PostgreSQL container image.
#
# postgres.database:
#   Database name.
#
# postgres.user:
#   Database username.
#
# postgres.password:
#   Database password.
#
# postgres.storage.size:
#   Requested persistent storage size.
#
# ingress.host:
#   Hostname used to access the CloudForge API.
#
#
# SECURITY WARNING:
#
# The username and password above are development-only credentials.
# They are included in Git as part of this learning environment.
#
# Do not use this approach for real production credentials.
#
# A Kubernetes Secret created from a committed values.yaml file
# does not make the original password private.
#
# Production systems should obtain credentials from a secure
# external secret-management solution.


# ============================================================
# 8. FILE 3 — .helmignore
# ============================================================

# Location:
#
# platform/charts/cloudforge/.helmignore
#
# Purpose:
# Specifies files that should be excluded when Helm packages
# the chart.
#
# CONTENT:

.git/
.gitignore
*.md
.helmignore

# This is similar in concept to .gitignore.
#
# Difference:
#   .gitignore  -> tells Git which files to ignore.
#   .helmignore -> tells Helm which files to exclude from packages.


# ============================================================
# 9. FILE 4 — templates/_helpers.tpl
# ============================================================

# Location:
#
# platform/charts/cloudforge/templates/_helpers.tpl
#
# Purpose:
# Defines reusable Helm template helpers.
#
# Instead of repeating names and labels throughout the chart,
# we define them once and reuse them.
#
# CONTENT:

{{- define "cloudforge.name" -}}
{{- .Chart.Name -}}
{{- end -}}

{{- define "cloudforge.fullname" -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}

{{- define "cloudforge.labels" -}}
app.kubernetes.io/name: {{ include "cloudforge.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
app.kubernetes.io/part-of: cloudforge
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
{{- end -}}

{{- define "cloudforge.selectorLabels" -}}
app.kubernetes.io/name: {{ include "cloudforge.name" . }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}

{{/* Database connection URL */}}
{{- define "cloudforge.databaseUrl" -}}
{{- printf "postgresql+psycopg://%s:%s@%s-postgres:5432/%s" .Values.postgres.user .Values.postgres.password (include "cloudforge.fullname" .) .Values.postgres.database -}}
{{- end -}}

# UNDERSTANDING HELPERS:
#
# cloudforge.name:
#   Returns the chart name.
#
# cloudforge.fullname:
#   Returns the Helm release name.
#
# cloudforge.labels:
#   Returns common Kubernetes labels.
#
# cloudforge.selectorLabels:
#   Returns labels used to identify the application's Pods.
#
# cloudforge.databaseUrl:
#   Builds the database connection URL.
#
#
# WHY IS databaseUrl IMPORTANT?
#
# It generates a URL using values.yaml.
#
# For our release name "cloudforge", it generates:
#
# postgresql+psycopg://cloudforge:cloudforge@cloudforge-postgres:5432/cloudforge
#
# Breakdown:
#
# postgresql+psycopg -> SQLAlchemy PostgreSQL driver
# cloudforge         -> Database username
# cloudforge         -> Database password
# cloudforge-postgres-> Kubernetes Service name
# 5432               -> PostgreSQL port
# cloudforge         -> Database name
#
# The hostname is the important part:
#
# cloudforge-postgres
#
# It matches the PostgreSQL Service created later.
#
# IMPORTANT HELM RULE:
#
# _helpers.tpl MUST be inside templates/.
#
# Incorrect:
#   cloudforge/_helpers.tpl
#
# Correct:
#   cloudforge/templates/_helpers.tpl
#
# Helm will not load this helper file from the chart root.
# If it is in the wrong location, templates using include
# may fail with an undefined helper error.


# ============================================================
# 10. FILE 5 — templates/serviceaccount.yaml
# ============================================================

# Purpose:
# Creates a Kubernetes ServiceAccount for the API Pod.
#
# A ServiceAccount gives a Pod an identity inside Kubernetes.
#
# CONTENT:

apiVersion: v1
kind: ServiceAccount
metadata:
  name: {{ include "cloudforge.fullname" . }}-api
  labels:
    {{- include "cloudforge.labels" . | nindent 4 }}

# Our API Pod will use this ServiceAccount.
#
# This does not automatically grant extra permissions.
# Kubernetes RBAC determines what permissions it has.


# ============================================================
# 11. FILE 6 — templates/postgres-secret.yaml
# ============================================================

# Purpose:
# Stores PostgreSQL environment variables in a Kubernetes Secret.
#
# CONTENT:

apiVersion: v1
kind: Secret
metadata:
  name: {{ include "cloudforge.fullname" . }}-postgres
  labels:
    {{- include "cloudforge.labels" . | nindent 4 }}
type: Opaque
stringData:
  POSTGRES_USER: {{ .Values.postgres.user | quote }}
  POSTGRES_PASSWORD: {{ .Values.postgres.password | quote }}
  POSTGRES_DB: {{ .Values.postgres.database | quote }}

# WHAT IS A KUBERNETES SECRET?
#
# A Secret stores sensitive configuration such as:
#
#   - Passwords
#   - API tokens
#   - Credentials
#
# WHY stringData?
#
# Kubernetes Secret supports:
#
# data:
#   Values must be base64-encoded.
#
# stringData:
#   Accepts ordinary strings.
#
# Kubernetes converts stringData into the Secret data format.
#
# IMPORTANT:
#
# Base64 is encoding, not encryption.
#
# A Secret does not automatically protect a password from
# someone who has permission to read that Secret.
#
# Also, this chart's password originates in values.yaml.
# Therefore, it is still present in the Git repository.
#
# This is acceptable only for this local development exercise.


# ============================================================
# 12. FILE 7 — templates/postgres-service.yaml
# ============================================================

# Purpose:
# Creates a stable network address for PostgreSQL.
#
# CONTENT:

apiVersion: v1
kind: Service
metadata:
  name: {{ include "cloudforge.fullname" . }}-postgres
  labels:
    {{- include "cloudforge.labels" . | nindent 4 }}
spec:
  type: ClusterIP
  ports:
    - port: 5432
      targetPort: 5432
      protocol: TCP
      name: postgres
  selector:
    {{- include "cloudforge.selectorLabels" . | nindent 4 }}
    component: postgres

# WHAT IS ClusterIP?
#
# ClusterIP exposes a Service inside the Kubernetes cluster.
#
# It is normally used for internal communication.
#
# Our API can connect to PostgreSQL through:
#
#   cloudforge-postgres:5432
#
# WHY component: postgres?
#
# Both API and PostgreSQL resources share common labels.
#
# The component label distinguishes PostgreSQL Pods from API Pods.
#
# Without the component label, the Service selector could match
# unintended Pods that share the other labels.
#
# This label ensures the PostgreSQL Service selects PostgreSQL.


# ============================================================
# 13. FILE 8 — templates/postgres-statefulset.yaml
# ============================================================

# Purpose:
# Deploys PostgreSQL using a StatefulSet.
#
# CONTENT:

apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: {{ include "cloudforge.fullname" . }}-postgres
  labels:
    {{- include "cloudforge.labels" . | nindent 4 }}
    component: postgres

spec:
  serviceName: {{ include "cloudforge.fullname" . }}-postgres
  replicas: 1

  selector:
    matchLabels:
      {{- include "cloudforge.selectorLabels" . | nindent 6 }}
      component: postgres

  template:
    metadata:
      labels:
        {{- include "cloudforge.selectorLabels" . | nindent 8 }}
        component: postgres

    spec:
      securityContext:
        fsGroup: 999

      containers:
        - name: postgres
          image: {{ .Values.postgres.image }}

          ports:
            - name: postgres
              containerPort: 5432
              protocol: TCP

          envFrom:
            - secretRef:
                name: {{ include "cloudforge.fullname" . }}-postgres

          readinessProbe:
            exec:
              command:
                - sh
                - -c
                - pg_isready -U $POSTGRES_USER -d $POSTGRES_DB
            initialDelaySeconds: 5
            periodSeconds: 5

          livenessProbe:
            exec:
              command:
                - sh
                - -c
                - pg_isready -U $POSTGRES_USER -d $POSTGRES_DB
            initialDelaySeconds: 30
            periodSeconds: 10

          resources:
            {{- toYaml .Values.postgres.resources | nindent 12 }}

          volumeMounts:
            - name: data
              mountPath: /var/lib/postgresql/data

  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes:
          - ReadWriteOnce
        resources:
          requests:
            storage: {{ .Values.postgres.storage.size }}

# WHY STATEFULSET INSTEAD OF DEPLOYMENT?
#
# A Deployment is commonly used for stateless applications.
#
# Example:
#   FastAPI application
#
# A StatefulSet is used when Pods need stable identities and
# persistent storage.
#
# Example:
#   PostgreSQL database
#
# Our database stores information on disk.
# We do not want database data to disappear just because
# a Pod gets recreated.
#
# The volumeClaimTemplates section requests persistent storage.
#
# Kubernetes creates a PersistentVolumeClaim for the StatefulSet.
#
# The database mounts that storage at:
#
# /var/lib/postgresql/data
#
#
# WHAT IS A PROBE?
#
# Readiness Probe:
#   Checks whether a container is ready to receive traffic.
#
# Liveness Probe:
#   Checks whether a container is still healthy.
#
# pg_isready:
#   PostgreSQL's own readiness-checking utility.
#
# PostgreSQL does not speak HTTP, so we use pg_isready
# instead of an HTTP health endpoint.


# ============================================================
# 14. FILE 9 — templates/api-deployment.yaml
# ============================================================

# Purpose:
# Deploys the CloudForge FastAPI application.
#
# CONTENT:

apiVersion: apps/v1
kind: Deployment
metadata:
  name: {{ include "cloudforge.fullname" . }}-api
  labels:
    {{- include "cloudforge.labels" . | nindent 4 }}
    component: api

spec:
  replicas: {{ .Values.api.replicaCount }}

  selector:
    matchLabels:
      {{- include "cloudforge.selectorLabels" . | nindent 6 }}
      component: api

  template:
    metadata:
      labels:
        {{- include "cloudforge.selectorLabels" . | nindent 8 }}
        component: api

    spec:
      serviceAccountName: {{ include "cloudforge.fullname" . }}-api

      securityContext:
        runAsNonRoot: true
        runAsUser: 999
        fsGroup: 999

      containers:
        - name: api
          image: "{{ .Values.api.image.repository }}:{{ .Values.api.image.tag }}"
          imagePullPolicy: {{ .Values.api.image.pullPolicy }}

          ports:
            - name: http
              containerPort: {{ .Values.api.port }}
              protocol: TCP

          env:
            - name: CF_DATABASE_URL
              value: {{ include "cloudforge.databaseUrl" . | quote }}

            - name: CF_SERVICE_VERSION
              value: {{ .Chart.AppVersion | quote }}

          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 5
            periodSeconds: 10

          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            initialDelaySeconds: 3
            periodSeconds: 5

          resources:
            {{- toYaml .Values.api.resources | nindent 12 }}

          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: false
            capabilities:
              drop:
                - ALL

# IMPORTANT CONCEPTS:
#
# Deployment:
#   Manages the API Pod.
#
# replicas:
#   Number of API instances.
#
# image:
#   Docker image used by the Pod.
#
# containerPort:
#   Port used by the FastAPI application.
#
# env:
#   Environment variables passed to the application.
#
# CF_DATABASE_URL:
#   Database connection URL.
#
# /health:
#   Liveness endpoint.
#
# /readyz:
#   Readiness endpoint.
#
#
# WHY DOES THE API USE cloudforge-postgres?
#
# The database URL helper generates:
#
# postgresql+psycopg://cloudforge:cloudforge@cloudforge-postgres:5432/cloudforge
#
# The hostname is the PostgreSQL Service name.
#
# Kubernetes DNS resolves it automatically inside the namespace.
#
# We do not need to hardcode a Pod IP address.


# ============================================================
# 15. FILE 10 — templates/api-service.yaml
# ============================================================

# Purpose:
# Creates a stable internal network address for the API.
#
# CONTENT:

apiVersion: v1
kind: Service
metadata:
  name: {{ include "cloudforge.fullname" . }}-api
  labels:
    {{- include "cloudforge.labels" . | nindent 4 }}
    component: api

spec:
  type: ClusterIP

  ports:
    - port: {{ .Values.api.port }}
      targetPort: http
      protocol: TCP
      name: http

  selector:
    {{- include "cloudforge.selectorLabels" . | nindent 4 }}
    component: api

# The API Service selects API Pods.
#
# It provides a stable internal endpoint.
#
# The Ingress will send incoming HTTP requests to this Service.


# ============================================================
# 16. FILE 11 — templates/ingress.yaml
# ============================================================

# Purpose:
# Exposes the CloudForge API through ingress-nginx.
#
# CONTENT:

{{- if .Values.ingress.enabled -}}
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: {{ include "cloudforge.fullname" . }}-api
  labels:
    {{- include "cloudforge.labels" . | nindent 4 }}

spec:
  ingressClassName: {{ .Values.ingress.className }}

  rules:
    - host: {{ .Values.ingress.host }}
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: {{ include "cloudforge.fullname" . }}-api
                port:
                  number: {{ .Values.api.port }}
{{- end }}

# WHAT IS INGRESS?
#
# An Ingress defines HTTP routing rules into Kubernetes.
#
# In our case:
#
# cloudforge.localhost
#       |
#       v
# ingress-nginx
#       |
#       v
# cloudforge-api Service
#       |
#       v
# FastAPI Pod
#
# ingress.enabled controls whether this resource is rendered.
#
# ingress.className tells Kubernetes which Ingress controller
# should process the rule.


# ============================================================
# 17. VERIFY THE CHART FILES
# ============================================================

# Return to the project root:

cd C:\projects\CloudForge

# Count all files, including hidden files:

(Get-ChildItem -Recurse -Force platform\charts\cloudforge -File |
  Measure-Object).Count

# Expected:
#
# 11

# List every file:

Get-ChildItem -Recurse -Force platform\charts\cloudforge -File |
  Select-Object FullName

# Check the helper file specifically:

Test-Path platform\charts\cloudforge\templates\_helpers.tpl

# Expected:
#
# True
#
# Also make sure this incorrect location does not contain the helper:

Test-Path platform\charts\cloudforge\_helpers.tpl

# Expected:
#
# False


# ============================================================
# 18. CHECK THE APP-TEMPLATE CHART
# ============================================================

# Check that the five PostgreSQL/API files were not accidentally
# placed inside app-template/templates/.

Get-ChildItem platform\charts\app-template\templates -Force

# app-template should contain its own templates:
#
# _helpers.tpl
# deployment.yaml
# ingress.yaml
# limitrange.yaml
# networkpolicy.yaml
# resourcequota.yaml
# service.yaml
# serviceaccount.yaml
#
# It should not contain:
#
# api-deployment.yaml
# api-service.yaml
# postgres-secret.yaml
# postgres-service.yaml
# postgres-statefulset.yaml


# ============================================================
# 19. BUILD THE DOCKER IMAGE
# ============================================================

# Kubernetes cannot automatically access an image that exists
# only in your local Docker image store.
#
# First build the CloudForge API image.

cd C:\projects\CloudForge

docker build -t cloudforge-api:latest ./backend

# Explanation:
#
# docker build:
#   Builds a container image.
#
# -t cloudforge-api:latest:
#   Names the image cloudforge-api with tag latest.
#
# ./backend:
#   Uses the backend directory as the Docker build context.


# ============================================================
# 20. LOAD THE IMAGE INTO KIND
# ============================================================

# Our Kubernetes cluster is named cloudforge.
#
# kind uses Docker containers as Kubernetes nodes.
#
# We need to make the locally built image available to that node.

kind load docker-image cloudforge-api:latest --name cloudforge

# Verify the image is available inside the kind node:

docker exec cloudforge-control-plane crictl images |
  findstr cloudforge-api

# Expected:
#
# docker.io/library/cloudforge-api
# latest
#
# WHY DO WE DO THIS?
#
# The API image was built locally.
#
# kind's node needs access to that image.
#
# Loading it avoids relying on an external image registry
# for this local development environment.


# ============================================================
# 21. LINT THE HELM CHARTS
# ============================================================

# Before deploying, validate the charts.

helm lint platform\charts\app-template

helm lint platform\charts\cloudforge

# Expected:
#
# 1 chart(s) linted, 0 chart(s) failed
#
# You might see:
#
# [INFO] Chart.yaml: icon is recommended
#
# This is an informational recommendation, not a chart failure.


# ============================================================
# 22. RENDER THE HELM TEMPLATE
# ============================================================

# Helm templates are not ordinary Kubernetes YAML files.
#
# They contain placeholders and template expressions.
#
# helm template renders those expressions into actual YAML.
#
# Run:

helm template cloudforge platform\charts\cloudforge `
  --namespace cloudforge-system `
  --show-only templates/api-deployment.yaml

# Look for:

# CF_DATABASE_URL:
#
# postgresql+psycopg://cloudforge:cloudforge@cloudforge-postgres:5432/cloudforge
#
# This is an important verification.
#
# It proves that:
#
# 1. Helm loaded values.yaml.
# 2. Helm loaded _helpers.tpl.
# 3. The databaseUrl helper executed.
# 4. The generated database hostname is cloudforge-postgres.
#
# If you see an error saying:
#
# function "cloudforge.databaseUrl" not defined
#
# Check whether _helpers.tpl is inside templates/.


# ============================================================
# 23. INSTALL THE CLOUD FORGE CHART
# ============================================================

# Now deploy the chart to Kubernetes.

helm install cloudforge platform\charts\cloudforge `
  --namespace cloudforge-system `
  --create-namespace

# Explanation:
#
# helm install:
#   Installs a Helm chart.
#
# cloudforge:
#   Name of the Helm release.
#
# platform\charts\cloudforge:
#   Local chart directory.
#
# --namespace cloudforge-system:
#   Deploys resources into this namespace.
#
# --create-namespace:
#   Creates the namespace if it does not already exist.
#
# Expected:
#
# NAME: cloudforge
# NAMESPACE: cloudforge-system
# STATUS: deployed
# REVISION: 1
#
# A Helm release is an installed instance of a Helm chart.


# ============================================================
# 24. CHECK THE KUBERNETES PODS
# ============================================================

kubectl get pods -n cloudforge-system

# Expected after startup:

# NAME                          READY   STATUS
# cloudforge-api-xxxxx          1/1     Running
# cloudforge-postgres-0         1/1     Running
#
# The API Pod name contains a generated suffix.
#
# The PostgreSQL Pod has a stable StatefulSet name:
#
# cloudforge-postgres-0
#
# WHAT DOES 1/1 MEAN?
#
# 1 container is ready out of 1 total container.
#
# WHAT DOES Running MEAN?
#
# The Pod is running.
#
# It does not by itself prove the application can reach
# the database. We will verify that with /readyz.


# ============================================================
# 25. WATCH POD STARTUP
# ============================================================

kubectl get pods -n cloudforge-system -w

# The -w flag means watch.
#
# Kubernetes updates the output as Pod status changes.
#
# You might temporarily see:
#
# Pending
# ContainerCreating
#
# These can be normal during startup.
#
# Wait until both Pods show:
#
# 1/1 Running
#
# Press Ctrl+C to stop watching.


# ============================================================
# 26. TROUBLESHOOTING
# ============================================================

# PROBLEM 1:
#
# ImagePullBackOff
#
# Meaning:
# Kubernetes cannot obtain the requested API image.
#
# Possible cause:
# The image was built locally but not loaded into kind.
#
# Fix:

kind load docker-image cloudforge-api:latest --name cloudforge

# Then check:

kubectl get pods -n cloudforge-system


# PROBLEM 2:
#
# PostgreSQL Pod remains Pending.
#
# Meaning:
# Kubernetes may be unable to provision the requested storage.
#
# Check PersistentVolumeClaims:

kubectl get pvc -n cloudforge-system

# Check StorageClasses:

kubectl get sc

# kind commonly provides a local-path StorageClass.
#
# The exact result should be checked in your cluster.
#
# If the PVC remains Pending, inspect its events:

kubectl describe pvc -n cloudforge-system


# PROBLEM 3:
#
# CrashLoopBackOff
#
# Meaning:
# The container repeatedly starts and exits.
#
# Inspect the Pod:

kubectl describe pod -n cloudforge-system POD_NAME

# Inspect its logs:

kubectl logs -n cloudforge-system POD_NAME --tail=50

# Replace POD_NAME with the actual Pod name.


# PROBLEM 4:
#
# Helm says:
#
# Error: repo platform not found
#
# First check that the chart directory exists:

Test-Path platform\charts\cloudforge\Chart.yaml

# If this returns False, Helm cannot find the local chart.
#
# This is a path or file-creation problem, not necessarily
# a Helm repository problem.


# PROBLEM 5:
#
# Helm says:
#
# function "cloudforge.databaseUrl" not defined
#
# Check the helper file:

Test-Path platform\charts\cloudforge\templates\_helpers.tpl

# It must be:
#
# cloudforge/templates/_helpers.tpl
#
# Not:
#
# cloudforge/_helpers.tpl


# PROBLEM 6:
#
# The PostgreSQL Service does not select the expected Pod.
#
# Inspect labels:

kubectl get pods -n cloudforge-system --show-labels

# Inspect the Service:

kubectl describe service cloudforge-postgres `
  -n cloudforge-system

# Check that the PostgreSQL Pod has:
#
# component=postgres
#
# The API Pod should have:
#
# component=api


# ============================================================
# 27. TEST THE API THROUGH INGRESS
# ============================================================

# We have an Ingress rule for:
#
# cloudforge.localhost
#
# Our kind cluster has host port mappings for HTTP and HTTPS.
#
# We can use curl.exe with --resolve to direct this hostname
# to 127.0.0.1 without changing the Windows hosts file.
#
# Test the health endpoint:

curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/health

# Expected:

# {"status":"healthy","service":"cloudforge","version":"1.0.0"}
#
# This verifies the HTTP routing path reaches the API.


# ============================================================
# 28. TEST DATABASE CONNECTIVITY
# ============================================================

# Now test the readiness endpoint:

curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/readyz

# Expected:

# {"status":"ready","checks":{"database":"ok"}}
#
# THIS IS THE MOST IMPORTANT TEST.
#
# Why?
#
# The response says:
#
# "database": "ok"
#
# That indicates the API's database readiness check succeeded.
#
# The intended connection path is:
#
# FastAPI Pod
#     |
#     v
# CF_DATABASE_URL
#     |
#     v
# cloudforge-postgres
#     |
#     v
# PostgreSQL Service
#     |
#     v
# PostgreSQL Pod
#     |
#     v
# Database query: SELECT 1
#     |
#     v
# Successful response
#
# If this test passes, we have verified much more than
# simply starting two containers.


# ============================================================
# 29. TEST SWAGGER DOCUMENTATION
# ============================================================

# FastAPI automatically provides Swagger UI at /docs.

curl.exe --resolve cloudforge.localhost:80:127.0.0.1 `
  http://cloudforge.localhost/docs

# The endpoint should return HTML.
#
# For the actual Swagger interface, open a browser:

# http://cloudforge.localhost/docs
#
# If the browser cannot resolve the hostname, you can add:
#
# 127.0.0.1 cloudforge.localhost
# 127.0.0.1 sample-app.localhost
#
# To:
#
# C:\Windows\System32\drivers\etc\hosts
#
# Edit the hosts file as Administrator.
#
# Note:
# curl.exe --resolve can work without modifying the hosts file.


# ============================================================
# 30. UNDERSTANDING THE COMPLETE REQUEST FLOW
# ============================================================

# When a client requests:
#
# http://cloudforge.localhost/readyz
#
# The request travels through these components:
#
# STEP 1:
# The client sends an HTTP request.
#
# STEP 2:
# ingress-nginx receives the request.
#
# STEP 3:
# The Ingress rule matches cloudforge.localhost.
#
# STEP 4:
# Ingress forwards the request to cloudforge-api Service.
#
# STEP 5:
# The API Service forwards traffic to the FastAPI Pod.
#
# STEP 6:
# FastAPI handles /readyz.
#
# STEP 7:
# The API uses CF_DATABASE_URL to connect to PostgreSQL.
#
# STEP 8:
# Kubernetes DNS resolves cloudforge-postgres.
#
# STEP 9:
# The PostgreSQL Service routes traffic to the database Pod.
#
# STEP 10:
# PostgreSQL executes SELECT 1.
#
# STEP 11:
# The API returns database: ok.
#
#
# COMPLETE ARCHITECTURE:
#
#        Client
#          |
#          v
#   cloudforge.localhost
#          |
#          v
#     ingress-nginx
#          |
#          v
#   cloudforge-api Service
#          |
#          v
#     FastAPI Pod
#          |
#          | CF_DATABASE_URL
#          v
# cloudforge-postgres Service
#          |
#          v
#   PostgreSQL Pod
#          |
#          v
#    Persistent Storage


# ============================================================
# 31. WHY WE USE DIFFERENT KUBERNETES RESOURCES
# ============================================================

# Resource             Purpose
#
# Deployment           Manages stateless API Pods.
#
# StatefulSet          Manages PostgreSQL with stable identity
#                      and persistent storage.
#
# Service              Provides stable networking for Pods.
#
# Secret               Supplies database credentials.
#
# ServiceAccount       Gives the API Pod a Kubernetes identity.
#
# Ingress              Defines HTTP routing into the cluster.
#
# PersistentVolumeClaim Requests persistent storage.
#
# Configurable values  Allow chart settings to be changed
#                      without rewriting every template.


# ============================================================
# 32. CHECKPOINT D — COMPLETION CHECKLIST
# ============================================================

# Before considering Checkpoint D complete, verify:

# [ ] cloudforge chart directory exists.
# [ ] Chart.yaml exists at the chart root.
# [ ] values.yaml exists at the chart root.
# [ ] .helmignore exists at the chart root.
# [ ] _helpers.tpl is inside templates/.
# [ ] All 8 template files exist.
# [ ] app-template contains only its own templates.
# [ ] Docker image builds successfully.
# [ ] Image is loaded into the kind cluster.
# [ ] helm lint succeeds for both charts.
# [ ] helm template renders the expected database URL.
# [ ] helm install reports STATUS: deployed.
# [ ] API Pod reaches 1/1 Running.
# [ ] PostgreSQL Pod reaches 1/1 Running.
# [ ] /health returns healthy.
# [ ] /readyz returns database: ok.
# [ ] /docs returns the Swagger UI HTML.


# ============================================================
# 33. WHAT WE HAVE ACHIEVED
# ============================================================

# Before Checkpoint D:
#
# Sample application:
#   Running inside Kubernetes.
#
# CloudForge platform:
#   Running through Docker Compose.
#
# After Checkpoint D:
#
# Sample application:
#   Running inside Kubernetes.
#
# CloudForge API:
#   Running inside Kubernetes.
#
# PostgreSQL:
#   Running inside Kubernetes with persistent storage.
#
# Ingress:
#   Routes cloudforge.localhost to the CloudForge API.
#
# Database connectivity:
#   Verified through /readyz.
#
# The same application code can run in different environments.
# We changed the deployment mechanism, not the application itself.


# ============================================================
# 34. RUNNING THE PROJECT WITH TASK
# ============================================================

#
# The Taskfile.yml is in the project root. It lets us use a few
# short commands instead of remembering every deployment command.
#
# Check that the required tools are available:
#
#   docker --version
#   kind version
#   kubectl version --client
#   helm version
#   task --version
#
# Start the local environment:
#
#   task up
#
# Task creates the kind cluster if needed, installs ingress-nginx,
# builds and loads the app images, and deploys CloudForge and the
# sample app with Helm.
#
# Check the deployment:
#
#   task e2e
#
# It waits for the Pods to be ready, requests the health,
# readiness, and documentation URLs, and checks for expected words
# in each response. curl sends the request; findstr checks the text.
# If a command fails, read its output to find the failing step.
#
# To see the Pods yourself:
#
#   kubectl get pods --all-namespaces
#
# Preview the commands without running them:
#
#   task --dry up
#
# Remove the local environment when finished:
#
#   task down
#
# WARNING: task down deletes the kind cluster and its local
# database data.
#
# These Taskfile commands use kind, kubectl, Helm, and curl
# directly. They do not need separate .ps1 helper files.


# ============================================================
# 35. REVISION QUESTIONS
# ============================================================

# Q1. What is Helm?
#
# A Kubernetes package manager that groups templates,
# configuration, and metadata into charts.
#
# Q2. What is Chart.yaml?
#
# The file containing Helm chart metadata.
#
# Q3. What is values.yaml?
#
# The file containing configurable chart values.
#
# Q4. What is _helpers.tpl?
#
# A file containing reusable Helm template helpers.
#
# Q5. Where must _helpers.tpl be located?
#
# Inside the chart's templates/ directory.
#
# Q6. Why do we use a StatefulSet for PostgreSQL?
#
# Because PostgreSQL needs stable identity and persistent storage.
#
# Q7. Why do we use a Deployment for FastAPI?
#
# Because the API is treated as a stateless application.
#
# Q8. What is a Kubernetes Service?
#
# A stable network endpoint for accessing Pods.
#
# Q9. Why does the API connect to cloudforge-postgres?
#
# Because that is the Kubernetes Service name for PostgreSQL.
#
# Q10. What does ClusterIP mean?
#
# A Service that is reachable internally within the cluster.
#
# Q11. What does Ingress do?
#
# Defines HTTP routing rules into the Kubernetes cluster.
#
# Q12. Why do we load the Docker image into kind?
#
# So the kind node can access the locally built image.
#
# Q13. What does ImagePullBackOff usually indicate?
#
# Kubernetes cannot obtain the requested container image.
#
# Q14. What does 1/1 Running mean?
#
# One container is ready out of one container in the Pod.
#
# Q15. Why is /readyz important?
#
# It checks whether the application is ready, including
# its configured database readiness check.
#
# Q16. What does database: ok prove?
#
# It indicates the API's database check succeeded.
#
# Q17. Is base64 encryption?
#
# No. Base64 is an encoding format.
#
# Q18. Why should production passwords not be committed
# in values.yaml?
#
# Because anyone with access to the repository may read them.
#
# Q19. What is a Helm release?
#
# An installed instance of a Helm chart.
#
# Q20. What is the difference between a chart and a release?
#
# Chart = deployment package.
# Release = installed instance of that package.


# ============================================================
# END OF NOTE 3
# ============================================================