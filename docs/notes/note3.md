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
# On a clean machine, task up takes roughly 70-95 seconds. On a
# warm machine, it takes less than one second because every task
# has a status: check that proves the work is already done.
#
# WHAT task up DOES:
#
#   cluster  -> creates the kind cluster if it is not running
#   ingress  -> installs ingress-nginx if it is not rolled out
#   build    -> builds and loads the images if they are not in kind
#   deploy   -> Helm installs both releases if they are not deployed
#
# The status: checks are the important part. They make task up
# idempotent: running it twice is safe, and the second run skips
# work that is already complete.
#
# Check the deployment:
#
#   task e2e
#
# It waits for the Pods to be ready, requests the health,
# readiness, and documentation URLs, and checks for expected words
# in each response. curl sends the request; findstr checks the text.
# The curl commands also use --retry, because ingress-nginx can
# return a short-lived 503 while it programs a newly created route.
#
# To see the Pods yourself:
#
#   kubectl get pods --all-namespaces
#
# Preview the commands without running them:
#
#   task --dry up
#
# When the environment is already warm, --dry prints
# "is up to date" for each task. To see the actual commands even
# when the status checks pass, use:
#
#   task --dry --force up
#
# Remove the local environment when finished:
#
#   task down
#
# WARNING: task down deletes the kind cluster and its local
# database data.
#
# FORCING A SINGLE STEP:
#
# The status checks prove that a step was already done. They do
# not detect that the source code changed. After editing backend
# or sample-app code, force only the build step:
#
#   task --force build
#
# After editing a Helm chart, force only the deploy step:
#
#   task --force deploy
#
# Do not run "task --force up" for this purpose. --force applies
# to every task in the chain, including cluster, so Task would try
# to create a cluster that already exists.
#
# These Taskfile commands use kind, kubectl, Helm, and curl
# directly. They do not need separate .ps1 helper files.
#
# The sections after the Helm revision questions explain the
# status: mechanism, how to test each task in isolation, common
# errors, the complete task up timeline, the annotated Taskfile,
# and the lessons from the findstr bug.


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


---

## Section A — How Task's `status:` check works

A Taskfile task can have three parts:

| Part | Purpose |
|---|---|
| `status:` | A list of commands that answer: "Is this task already done?" |
| `cmds:` | The commands that do the work when the answer is no. |
| `deps:` | Tasks that must run before this task. |

Task runs the `status:` commands first. If every status command exits with code 0, Task prints `task: Task "name" is up to date` and skips the `cmds:`. If any status command exits with a non-zero code, Task runs the `cmds:`.

The exit code is the signal. Task does not read the text. A command that prints `cloudforge` but exits 1 is a failed status check. A command that prints nothing but exits 0 is a successful status check.

### The decision flow

```text
task cluster
     |
     v
+-----------------------------+
| run status: command(s)      |
| docker ps ... | findstr /i  |
+-----------------------------+
     |
     +---- exit 0 ----> "task: Task "cluster" is up to date"
     |                  (cmds: are skipped)
     |
     +---- exit 1 ----> run cmds:
                        kind create cluster --config kind/cluster.yaml
```

The same flow applies to every task with a `status:` block: `cluster`, `ingress`, `build`, and `deploy`.

### Why we need status checks: idempotency

Idempotent means: running the operation once has the same end state as running it many times. `task up` should be safe to run repeatedly. Without a status check, the second run would execute:

```powershell
kind create cluster --config kind/cluster.yaml
```

and fail with:

```text
ERROR: failed to create cluster: node(s) already exist for a cluster with the name "cloudforge"
```

The cluster is already there. The command is not wrong; it is simply not idempotent. The status check turns "create the cluster" into "create the cluster only if it is not already running".

### The Windows gotcha: CRLF versus `findstr /x`

The original status command was:

```yaml
status:
  - '{{.KIND}} get clusters | findstr /x /c:"{{.CLUSTER_NAME}}"'
```

On Windows, `kind get clusters` writes:

```text
cloudforge\r\n
```

`\r` is a carriage return. `\n` is a line feed. Together they are CRLF, the Windows line ending.

`findstr /x` means exact line match. When `findstr` reads from a pipe, the carriage return can remain part of the line. The comparison becomes:

```text
"cloudforge\r"  vs  "cloudforge"
```

Those are not equal, so `findstr` prints nothing and exits 1. The output looks identical on screen because `\r` only moves the cursor back to the start of the line. You cannot see it in the terminal.

The important lesson: the failure depends on how the text reaches `findstr`. An interactive PowerShell pipeline may normalize the text and make the command appear to work, while Task runs the command through `cmd.exe` and gets a different result. That is why the status check must be tested through Task, not only by typing the pipeline into PowerShell.

### The fix: use a structured command, then a substring match

The final status check is:

```yaml
status:
  - '{{.DOCKER}} ps --filter "name={{.CLUSTER_NAME}}-control-plane" --filter "status=running" --format "{{"{{"}}.Names{{"}}"}}" | findstr /i {{.CLUSTER_NAME}}'
```

After Task renders the variables, the command is:

```powershell
docker ps --filter "name=cloudforge-control-plane" --filter "status=running" --format "{{.Names}}" | findstr /i cloudforge
```

Break it down:

| Part | Meaning |
|---|---|
| `docker ps` | List containers. |
| `--filter "name=cloudforge-control-plane"` | Keep only the kind control-plane container for this cluster. |
| `--filter "status=running"` | Keep only containers that are running, not stopped. |
| `--format "{{.Names}}"` | Print only the container name. |
| `findstr /i cloudforge` | Substring match, case-insensitive. |

`findstr /i` does not care about the trailing `\r`. The substring `cloudforge` is present, so it exits 0. If the container is missing or stopped, `docker ps` prints nothing, `findstr` exits 1, and Task runs `kind create cluster`.

The `{{"{{"}}.Names{{"}}"}}` part is Task template escaping. Task uses `{{ ... }}` for its own variables. Docker uses `{{ .Names }}` for its format strings. To tell Task "print these braces literally", write `{{"{{"}}` for the opening braces and `{{"}}"}}` for the closing braces. Without the escape, Task would try to evaluate `.Names` as a Task variable.

### The status checks in the final Taskfile

| Task | Status command | Exit 0 means |
|---|---|---|
| `cluster` | `docker ps ... \| findstr /i cloudforge` | The kind control-plane container is running. |
| `ingress` | `kubectl rollout status deployment/ingress-nginx-controller -n ingress-nginx --timeout=5s` | The ingress controller is rolled out. |
| `build` | `docker exec cloudforge-control-plane crictl images \| findstr /i cloudforge-api` (and the same for `sample-app`) | Both images are already inside the kind node. |
| `deploy` | `helm status cloudforge -n cloudforge-system \| findstr /i /c:"STATUS: deployed"` (and the same for `sample-app`) | Both Helm releases are deployed. |

Two status commands in one task are allowed. Task requires all of them to exit 0 before it skips the task.

### Test the status check in isolation

Do not test a status check by reading the output. Test the exit code. Run these three steps in order.

**Step 1 — cluster running.**

```powershell
cd C:\projects\CloudForge
kind create cluster --config kind/cluster.yaml   # only if it is not already running
docker ps --filter "name=cloudforge-control-plane" --filter "status=running" --format "{{.Names}}" | findstr /i cloudforge
echo "exit: $LASTEXITCODE"
task cluster
```

Expected:

```text
cloudforge-control-plane
exit: 0
task: Task "cluster" is up to date
```

**Step 2 — cluster deleted.**

```powershell
task down
docker ps --filter "name=cloudforge-control-plane" --filter "status=running" --format "{{.Names}}" | findstr /i cloudforge
echo "exit: $LASTEXITCODE"
```

Expected:

```text
exit: 1
```

No container name is printed because the cluster is gone.

**Step 3 — recreate and confirm the skip.**

```powershell
task cluster
task cluster
```

Expected: the first command creates the cluster; the second prints:

```text
task: Task "cluster" is up to date
```

The second command should finish in well under a second.

### Testing traps to avoid

| Trap | Why it misleads | What to do instead |
|---|---|---|
| Testing only in PowerShell | PowerShell may normalize line endings in a pipeline, so the CRLF bug can disappear. | Test with `task`, or run the exact command through `cmd.exe`. |
| `echo %ERRORLEVEL%` inside a compound `cmd` command | `%ERRORLEVEL%` is expanded when the whole line is parsed, before the first command runs. It can show the previous exit code. | Use `echo exit=%ERRORLEVEL%` on its own line in a `.bat` file, or use `$LASTEXITCODE` in PowerShell. |
| Looking at output only | A command can print the right text and still exit 1. | Check `$LASTEXITCODE`. |
| Using `/x` for a line from a pipe | CRLF can become part of the line. | Use `/i` substring matching or a structured tool such as `docker ps`. |

### Status checks and forced runs

A status check answers "is the expected state present?", not "is the source code new?". The `build` status check only proves that the image names exist inside the kind node. If you edit the backend code, the old image still satisfies the check.

Use `--force` on the specific task:

```powershell
task --force build
task --force deploy
```

Do not use `task --force up` to force one step. `--force` applies to every task in the chain, including `cluster`, so Task would try to create a cluster that already exists.

---

## Section B — Testing the Taskfile in isolation

Debugging a whole pipeline is slow. If `task up` fails, you do not know whether the problem is the cluster, the ingress controller, the image build, or Helm. Run the tasks one at a time.

### The tasks you can run individually

| Command | What it proves |
|---|---|
| `task cluster` | The kind cluster exists and the status check recognizes it. |
| `task ingress` | ingress-nginx is installed and the controller is rolled out. |
| `task build` | Both images are built and loaded into the kind node. |
| `task deploy` | Both Helm releases are installed and deployed. |
| `task e2e` | The Pods are ready and all six HTTP checks pass. |
| `task test` | Runs the backend lint, format, type, and unit checks. |

Each task evaluates its own `status:` block. Running `task build` does not run `cluster`, `ingress`, or `deploy`. That independence is what makes isolation testing useful.

The `test` task calls `ruff`, `mypy`, and `pytest` directly, so the backend virtual environment must be active (or its `Scripts` directory must be on `PATH`). Activate it from the repository root before running `task test`:

```powershell
.\.venv\Scripts\Activate.ps1
task test
```

### See what Task knows

```powershell
task --list
```

Expected: the available tasks and their descriptions.

```powershell
task --summary build
```

Expected: the task description, the resolved variables, and the commands. `--summary` does not execute anything.

```powershell
task --status cluster
echo "exit: $LASTEXITCODE"
```

Expected when the cluster is running: exit 0. When the cluster is missing: exit 1. `--status` is useful in scripts and CI because it reports the decision without doing the work.

### Preview without running

```powershell
task --dry up
```

When the stack is warm, Task reports that each task is up to date. When the stack is cold, it prints the commands that would run.

To see the commands even when the status checks pass, add `--force`:

```powershell
task --dry --force up
```

Expected output (abbreviated):

```text
task: [cluster] kind create cluster --config kind/cluster.yaml
task: [ingress] kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.11.3/deploy/static/provider/kind/deploy.yaml
task: [ingress] kubectl rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=120s
task: [build] docker build -t cloudforge-api:latest ./backend
task: [build] kind load docker-image cloudforge-api:latest --name cloudforge
task: [build] docker build -t sample-app:latest ./sample-app
task: [build] kind load docker-image sample-app:latest --name cloudforge
task: [deploy] helm upgrade --install cloudforge platform/charts/cloudforge --namespace cloudforge-system --create-namespace
task: [deploy] helm upgrade --install sample-app platform/charts/app-template --namespace cf-sample-app --create-namespace --set ingress.host=sample-app.localhost
```

`--dry` still reads the status checks, but it does not execute the `cmds:`. `--dry --force` ignores the status checks and prints the commands. Neither form changes the cluster.

### Test one status check at a time

Cluster:

```powershell
docker ps --filter "name=cloudforge-control-plane" --filter "status=running" --format "{{.Names}}" | findstr /i cloudforge
echo "exit: $LASTEXITCODE"
```

Expected: `cloudforge-control-plane`, then `exit: 0`.

Ingress:

```powershell
kubectl rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=5s
echo "exit: $LASTEXITCODE"
```

Expected: `deployment "ingress-nginx-controller" successfully rolled out`, then `exit: 0`.

Build:

```powershell
docker exec cloudforge-control-plane crictl images | findstr /i cloudforge-api
echo "exit: $LASTEXITCODE"
docker exec cloudforge-control-plane crictl images | findstr /i sample-app
echo "exit: $LASTEXITCODE"
```

Expected: one image line for each, then `exit: 0` twice.

Deploy:

```powershell
helm status cloudforge --namespace cloudforge-system | findstr /i /c:"STATUS: deployed"
echo "exit: $LASTEXITCODE"
helm status sample-app --namespace cf-sample-app | findstr /i /c:"STATUS: deployed"
echo "exit: $LASTEXITCODE"
```

Expected: `STATUS: deployed` twice, then `exit: 0` twice.

### Test the exact shell Task uses

Task uses `cmd.exe` on Windows. If you want to see exactly what Task sees, run the command through `cmd.exe` from PowerShell:

```powershell
cmd /c 'docker ps --filter "name=cloudforge-control-plane" --filter "status=running" --format "{{.Names}}" | findstr /i cloudforge'
echo "exit: $LASTEXITCODE"
```

The single quotes in PowerShell preserve the double quotes for `cmd.exe`. This is the closest interactive test to Task's own execution.

For a completely faithful test, put the command in a temporary `.bat` file and run it:

```powershell
$bat = Join-Path $env:TEMP "status-test.bat"
Set-Content -LiteralPath $bat -Value @'
docker ps --filter "name=cloudforge-control-plane" --filter "status=running" --format "{{.Names}}" | findstr /i cloudforge
echo exit=%ERRORLEVEL%
'@ -Encoding ASCII
cmd /c $bat
Remove-Item -LiteralPath $bat
```

The `echo exit=%ERRORLEVEL%` line must be on its own line. If it is on the same line after `&`, `cmd.exe` expands it before the first command runs.

### The pattern: verify each piece, then compose

1. Test the status command and read its exit code.
2. Run the task and confirm it either skips or does the work.
3. Check the observable result: `kind get clusters`, `kubectl get pods`, `helm list`, `curl.exe`.
4. Only then run `task up`.

This is how the findstr bug should have been found: the status command's exit code was the failing piece. The full pipeline reported a misleading symptom ("node(s) already exist") because the real failure happened one step earlier.

### Actual warm-run proof

With all four tasks complete, `task up` prints:

```text
task: Task "cluster" is up to date
task: Task "ingress" is up to date
task: Task "build" is up to date
task: Task "deploy" is up to date
```

Measured in this project: 0.67 seconds. That is the idempotency proof. The commands are not running; the status checks are proving that they do not need to run.

---

## Section C — Troubleshooting the Taskfile

Five concrete errors, with the symptom, the cause, and the fix.

### C.1 `task cluster` says "node(s) already exist"

Symptom:

```text
task: [cluster] kind create cluster --config kind/cluster.yaml
ERROR: failed to create cluster: node(s) already exist for a cluster with the name "cloudforge"
```

Cause: the `status:` check returned a non-zero exit code even though the cluster was running. The old check used `findstr /x`, an exact-line match. The line from `kind get clusters` ended in CRLF, so the comparison was `cloudforge\r` against `cloudforge`.

Diagnose with verbose mode:

```powershell
task --verbose cluster
```

Look for:

```text
task: status command kind get clusters | findstr /x /c:"cloudforge" exited non-zero: exit status 1
```

Fix: use the docker-based check:

```yaml
status:
  - '{{.DOCKER}} ps --filter "name={{.CLUSTER_NAME}}-control-plane" --filter "status=running" --format "{{"{{"}}.Names{{"}}"}}" | findstr /i {{.CLUSTER_NAME}}'
```

Verify:

```powershell
task cluster
```

Expected:

```text
task: Task "cluster" is up to date
```

Do not delete the cluster to work around this error. Deleting it also deletes the local database data, and the next `task up` has to rebuild everything. Fix the check instead.

### C.2 `helm upgrade --install` says "release does not exist"

Symptom:

```text
Release "cloudforge" does not exist. Installing it now.
```

Cause: this is normal on the first run. `helm upgrade --install` tells Helm: upgrade the release if it exists, install it if it does not. The message is informational, not an error.

Check the result:

```powershell
helm list -A
helm status cloudforge --namespace cloudforge-system
```

Expected:

```text
NAME        NAMESPACE          REVISION  STATUS    CHART
cloudforge  cloudforge-system  1         deployed  cloudforge-0.1.0
```

The `STATUS: deployed` line is the proof. A release in `failed` status is different: inspect it with `helm status` and `kubectl get pods -n cloudforge-system`.

| Command | If the release exists | If the release does not exist |
|---|---|---|
| `helm install` | Fails with "cannot re-use a name that is still in use" | Installs it |
| `helm upgrade` | Upgrades it | Fails with "release: not found" |
| `helm upgrade --install` | Upgrades it | Installs it |

For an idempotent Taskfile, `helm upgrade --install` is the right choice.

### C.3 `task e2e` fails with a 503 from nginx

Symptom:

```text
curl: (22) The requested URL returned error: 503
```

Cause: nginx accepted the request but had no ready backend for that host yet. The Pods can be Ready while the ingress controller is still programming the new Ingress rule and endpoints. The window is usually one or two seconds.

Diagnose:

```powershell
kubectl get pods -A
kubectl get ingress -A
kubectl get endpoints -n cloudforge-system
kubectl get endpoints -n cf-sample-app
```

A healthy result has a controller Pod in `Running`, both Ingress objects with a host, and endpoints for `cloudforge-api` and `sample-app`.

The final `e2e` task handles the short window with curl retries:

```powershell
curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/health
```

`--retry 10` retries transient failures, including HTTP 503. `--retry-delay 2` waits two seconds between attempts. `--retry-connrefused` also retries a connection that is refused while the controller is starting.

In the verified run, the first health check saw two 503 responses and then succeeded. `task e2e` still passed all six checks. The retries are not hiding a failure; they are waiting for a known startup window.

If the 503 persists, inspect the controller logs:

```powershell
kubectl logs -n ingress-nginx deployment/ingress-nginx-controller --tail=50
```

Do not remove `--fail` to make the test pass. Without `--fail`, curl exits 0 even for an HTTP error, and the test would report success while the site is broken.

### C.4 `task up` runs `build` and `ingress` twice

Symptom: the build output or the ingress apply output appears twice during `task up`.

Cause: the same task is reached through two paths. The common pattern is a `deps:` entry on `deploy` plus an explicit `cmds: - task: build` in `up`. Task runs the `deps` before `deploy` and the explicit call before that.

Check the Taskfile:

```powershell
Select-String -Path Taskfile.yml -Pattern "deps:|task:"
```

The final Taskfile uses `cmds: - task: ...` in `up` and no `deps:` at all. Each task appears exactly once:

```yaml
up:
  cmds:
    - task: cluster
    - task: ingress
    - task: build
    - task: deploy
```

Difference between the two styles:

| Style | When it runs | Order |
|---|---|---|
| `deps:` | Before the task's own `cmds:` | Dependencies may run in parallel. |
| `cmds: - task: name` | As one step in the task's command list | Runs in the order written. |

For a learning Taskfile, the explicit `cmds` list is easier to read and easier to debug.

### C.5 `findstr` returns nothing when the string is present

Symptom: you can see the text in the terminal, but the pipeline prints nothing and exits 1.

Causes and fixes:

| Cause | Example | Fix |
|---|---|---|
| Exact match with CRLF | `findstr /x /c:"cloudforge"` | Use `findstr /i cloudforge` or a structured command such as `docker ps`. |
| Case mismatch | `findstr "CloudForge"` | Add `/i`. |
| Text is on stderr | Some tools print errors to stderr | Add `2>&1` before the pipe if you really need to search it. |
| Pattern has special characters | `.` or `\` in the pattern | Use `/c:"literal text"` or a carefully escaped `/r` regex. |
| No input at all | The previous command failed | Check the previous command's exit code first. |

Two safe forms:

```powershell
kind get clusters | findstr /i "cloudforge"
kind get clusters | findstr /r ".*cloudforge.*"
```

`findstr` prints nothing and exits 1 when there is no match. That is normal, and it is exactly the behavior a `status:` check needs.

---

## Section D — The complete `task up` timeline

This is the trace of a clean run and a warm run.

### Clean run versus warm run

| Stage | What Task runs | Clean run | Warm run |
|---|---|---|---|
| `cluster` | status check, then `kind create cluster` | about 15 seconds | under 0.1 seconds (skipped) |
| `ingress` | status check, then `kubectl apply` and `kubectl rollout status` | about 20-30 seconds | under 0.1 seconds (skipped) |
| `build` | status check, then two `docker build` and two `kind load` commands | about 30-40 seconds | under 0.1 seconds (skipped) |
| `deploy` | status check, then two `helm upgrade --install` commands | about 5-10 seconds | under 0.1 seconds (skipped) |
| **Total** | | **about 73 seconds** | **about 0.67 seconds** |

The measured clean run in this project was 73.3 seconds. An earlier run with a cold sample-app dependency cache took 94 seconds. The difference is Docker layer caching, not Task.

### Step 1 — `task cluster`

Task runs the status command:

```powershell
docker ps --filter "name=cloudforge-control-plane" --filter "status=running" --format "{{.Names}}" | findstr /i cloudforge
```

On a clean machine, `docker ps` prints nothing and `findstr` exits 1. Task runs:

```powershell
kind create cluster --config kind/cluster.yaml
```

kind creates one Docker container named `cloudforge-control-plane`. That container is the Kubernetes control plane. The `kind/cluster.yaml` file maps host ports 80 and 443 into the node so ingress-nginx can receive traffic from Windows.

On a warm machine, the status command prints `cloudforge-control-plane` and exits 0. Task prints `task: Task "cluster" is up to date` and skips creation.

### Step 2 — `task ingress`

Status:

```powershell
kubectl rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=5s
```

On a clean machine, the namespace does not exist yet, so the command exits non-zero. Task applies the ingress-nginx manifest and waits up to 120 seconds:

```powershell
kubectl apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-v1.11.3/deploy/static/provider/kind/deploy.yaml
kubectl rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=120s
```

On a warm machine, the rollout status exits 0 and Task skips both commands.

### Step 3 — `task build`

Status:

```powershell
docker exec cloudforge-control-plane crictl images | findstr /i cloudforge-api
docker exec cloudforge-control-plane crictl images | findstr /i sample-app
```

`crictl` is the container runtime CLI inside the kind node. It shows the images the node can actually use. This is stronger than checking only the local Docker image list, because an image can exist on Windows and still be missing from the node.

On a clean machine, the images are missing. Task builds and loads both:

```powershell
docker build -t cloudforge-api:latest ./backend
kind load docker-image cloudforge-api:latest --name cloudforge
docker build -t sample-app:latest ./sample-app
kind load docker-image sample-app:latest --name cloudforge
```

On a warm machine, both `findstr` commands exit 0 and Task skips the builds and loads.

### Step 4 — `task deploy`

Status:

```powershell
helm status cloudforge --namespace cloudforge-system | findstr /i /c:"STATUS: deployed"
helm status sample-app --namespace cf-sample-app | findstr /i /c:"STATUS: deployed"
```

On a clean machine, the releases do not exist, so the status commands exit non-zero. Task installs both:

```powershell
helm upgrade --install cloudforge platform/charts/cloudforge --namespace cloudforge-system --create-namespace
helm upgrade --install sample-app platform/charts/app-template --namespace cf-sample-app --create-namespace --set ingress.host=sample-app.localhost
```

On a warm machine, both releases report `STATUS: deployed` and Task skips the Helm commands.

### Step 5 — `task e2e` (separate command)

`task e2e` is intentionally separate from `task up`. `up` builds the environment; `e2e` proves it works. The task:

1. Waits for every Pod in `cloudforge-system` to be Ready.
2. Waits for every Pod in `cf-sample-app` to be Ready.
3. Runs six HTTP checks through ingress-nginx.

| # | URL | Expected text |
|---|---|---|
| 1 | `http://cloudforge.localhost/health` | `status` and `healthy` |
| 2 | `http://cloudforge.localhost/readyz` | `database` and `ok` |
| 3 | `http://cloudforge.localhost/docs` | `swagger` |
| 4 | `http://sample-app.localhost/` | `service` and `sample-app` |
| 5 | `http://sample-app.localhost/health` | `status` and `healthy` |
| 6 | `http://sample-app.localhost/readyz` | `status` and `ready` |

Each request uses `--resolve` to map the hostname to `127.0.0.1`, so no hosts-file edit is required.

### The full flow

```text
task up
   |
   +--> cluster
   |      status: docker ps | findstr /i cloudforge
   |      exit 1 -> kind create cluster
   |      exit 0 -> skip
   |
   +--> ingress
   |      status: kubectl rollout status --timeout=5s
   |      exit 1 -> kubectl apply + rollout status --timeout=120s
   |      exit 0 -> skip
   |
   +--> build
   |      status: crictl images | findstr cloudforge-api
   |              crictl images | findstr sample-app
   |      exit 1 -> docker build x2 + kind load x2
   |      exit 0 -> skip
   |
   +--> deploy
   |      status: helm status | findstr "STATUS: deployed"
   |      exit 1 -> helm upgrade --install x2
   |      exit 0 -> skip
   |
   v
task e2e (separate)
   |
   +--> kubectl wait for Pods
   +--> six curl checks with retries
```

### Measured warm output

```text
task: Task "cluster" is up to date
task: Task "ingress" is up to date
task: Task "build" is up to date
task: Task "deploy" is up to date

TotalSeconds
------------
   0.6728906
```

That is the complete warm timeline. The work is not faster; it is skipped.

---

## Section E — How to read the final Taskfile

This is the complete working `Taskfile.yml` after the fix. Every line is explained below.

```yaml
version: '3'

vars:
  CLUSTER_NAME: cloudforge
  NAMESPACE: cloudforge-system
  INGRESS_NGINX_VERSION: v1.11.3
  KUBECTL: kubectl
  HELM: helm
  KIND: kind
  DOCKER: docker

tasks:
  default:
    desc: Show available tasks
    cmds:
      - task --list

  up:
    desc: Bring up the full local stack (idempotent)
    cmds:
      - task: cluster
      - task: ingress
      - task: build
      - task: deploy

  down:
    desc: Destroy the local kind cluster
    cmds:
      - '{{.KIND}} delete cluster --name {{.CLUSTER_NAME}}'

  cluster:
    desc: Create the kind cluster if it does not exist
    status:
      - '{{.DOCKER}} ps --filter "name={{.CLUSTER_NAME}}-control-plane" --filter "status=running" --format "{{"{{"}}.Names{{"}}"}}" | findstr /i {{.CLUSTER_NAME}}'
    cmds:
      - '{{.KIND}} create cluster --config kind/cluster.yaml'

  ingress:
    desc: Install ingress-nginx into the cluster
    status:
      - '{{.KUBECTL}} rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=5s'
    cmds:
      - '{{.KUBECTL}} apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-{{.INGRESS_NGINX_VERSION}}/deploy/static/provider/kind/deploy.yaml'
      - '{{.KUBECTL}} rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=120s'

  build:
    desc: Build Docker images and load them into kind
    status:
      - '{{.DOCKER}} exec {{.CLUSTER_NAME}}-control-plane crictl images | findstr /i cloudforge-api'
      - '{{.DOCKER}} exec {{.CLUSTER_NAME}}-control-plane crictl images | findstr /i sample-app'
    cmds:
      - '{{.DOCKER}} build -t cloudforge-api:latest ./backend'
      - '{{.KIND}} load docker-image cloudforge-api:latest --name {{.CLUSTER_NAME}}'
      - '{{.DOCKER}} build -t sample-app:latest ./sample-app'
      - '{{.KIND}} load docker-image sample-app:latest --name {{.CLUSTER_NAME}}'

  deploy:
    desc: Helm install CloudForge and sample-app
    status:
      - '{{.HELM}} status cloudforge --namespace {{.NAMESPACE}} | findstr /i /c:"STATUS: deployed"'
      - '{{.HELM}} status sample-app --namespace cf-sample-app | findstr /i /c:"STATUS: deployed"'
    cmds:
      - '{{.HELM}} upgrade --install cloudforge platform/charts/cloudforge --namespace {{.NAMESPACE}} --create-namespace'
      - '{{.HELM}} upgrade --install sample-app platform/charts/app-template --namespace cf-sample-app --create-namespace --set ingress.host=sample-app.localhost'

  test:
    desc: Run backend unit tests, lint, and type checks
    dir: backend
    cmds:
      - ruff check .
      - ruff format --check .
      - mypy app
      - pytest -v -m "not integration"

  e2e:
    desc: End-to-end smoke test against the running cluster
    cmds:
      - '{{.KUBECTL}} wait --namespace cloudforge-system --for=condition=Ready pod --all --timeout=120s'
      - '{{.KUBECTL}} wait --namespace cf-sample-app --for=condition=Ready pod --all --timeout=120s'
      - 'curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/health | findstr /i /r /c:status.*healthy'
      - 'curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/readyz | findstr /r /c:database.*ok'
      - 'curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/docs | findstr /i /c:swagger > NUL'
      - 'curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve sample-app.localhost:80:127.0.0.1 http://sample-app.localhost/ | findstr /i /r /c:service.*sample-app'
      - 'curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve sample-app.localhost:80:127.0.0.1 http://sample-app.localhost/health | findstr /i /r /c:status.*healthy'
      - 'curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve sample-app.localhost:80:127.0.0.1 http://sample-app.localhost/readyz | findstr /i /r /c:status.*ready'

  aws:up:
    desc: Provision AWS infrastructure (D5)
    cmds:
      - echo "Not implemented yet — Day 5 task"

  aws:down:
    desc: Destroy AWS infrastructure (D5)
    cmds:
      - echo "Not implemented yet — Day 5 task"

  demo:
    desc: Seed demo data and open the browser
    cmds:
      - echo "Not implemented yet — Day 3 task"
```

### Top-level keys

| Key | Why it is there |
|---|---|
| `version: '3'` | Selects the Taskfile schema version. Task 3.x understands it. |
| `vars:` | Defines values once and reuses them with `{{.NAME}}`. |
| `tasks:` | The task definitions. |

### The variables

| Variable | Value | Used by |
|---|---|---|
| `CLUSTER_NAME` | `cloudforge` | `cluster`, `down`, `build` |
| `NAMESPACE` | `cloudforge-system` | `deploy` |
| `INGRESS_NGINX_VERSION` | `v1.11.3` | `ingress` |
| `KUBECTL` | `kubectl` | `ingress`, `e2e` |
| `HELM` | `helm` | `deploy` |
| `KIND` | `kind` | `cluster`, `down`, `build` |
| `DOCKER` | `docker` | `cluster`, `build` |

Changing a value here changes every command that uses it. That is why the cluster name appears in the docker filter, the kind commands, and the helm release names without being repeated as a literal.

### `default`

```yaml
default:
  desc: Show available tasks
  cmds:
    - task --list
```

Running `task` with no arguments runs `default`, which lists the tasks. This is a discoverability feature, not part of the deployment.

### `up`

```yaml
up:
  desc: Bring up the full local stack (idempotent)
  cmds:
    - task: cluster
    - task: ingress
    - task: build
    - task: deploy
```

`up` is an orchestrator. It does not contain deployment commands itself. It calls four tasks in order. Each called task evaluates its own `status:` block, so `up` inherits idempotency from its children.

`up` has no `status:` of its own. That is intentional: it should always check its children. A warm run is fast because the children skip themselves.

### `down`

```yaml
down:
  desc: Destroy the local kind cluster
  cmds:
    - '{{.KIND}} delete cluster --name {{.CLUSTER_NAME}}'
```

`down` deletes the kind cluster. It has no status check because "already deleted" is not a useful precondition; running it when the cluster is absent returns an error from kind. The warning in the note is real: this deletes the cluster's local database data.

### `cluster`

```yaml
cluster:
  desc: Create the kind cluster if it does not exist
  status:
    - '{{.DOCKER}} ps --filter "name={{.CLUSTER_NAME}}-control-plane" --filter "status=running" --format "{{"{{"}}.Names{{"}}"}}" | findstr /i {{.CLUSTER_NAME}}'
  cmds:
    - '{{.KIND}} create cluster --config kind/cluster.yaml'
```

The status check asks Docker whether the control-plane container is running. This is the fix for the findstr bug. The command uses `findstr /i`, not `/x`, so the trailing carriage return does not matter.

`kind/cluster.yaml` supplies the cluster configuration: one control-plane node, the `ingress-ready=true` label, and host port mappings for 80 and 443.

### `ingress`

```yaml
ingress:
  desc: Install ingress-nginx into the cluster
  status:
    - '{{.KUBECTL}} rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=5s'
  cmds:
    - '{{.KUBECTL}} apply -f https://raw.githubusercontent.com/kubernetes/ingress-nginx/controller-{{.INGRESS_NGINX_VERSION}}/deploy/static/provider/kind/deploy.yaml'
    - '{{.KUBECTL}} rollout status deployment/ingress-nginx-controller --namespace ingress-nginx --timeout=120s'
```

The status check is a five-second rollout check. On a warm cluster it succeeds immediately. On a cold cluster the namespace does not exist, so it fails quickly and the task applies the manifest.

The second command waits up to 120 seconds for the controller Deployment to roll out. The first command only submits the manifest; it does not wait for the Pods.

### `build`

```yaml
build:
  desc: Build Docker images and load them into kind
  status:
    - '{{.DOCKER}} exec {{.CLUSTER_NAME}}-control-plane crictl images | findstr /i cloudforge-api'
    - '{{.DOCKER}} exec {{.CLUSTER_NAME}}-control-plane crictl images | findstr /i sample-app'
  cmds:
    - '{{.DOCKER}} build -t cloudforge-api:latest ./backend'
    - '{{.KIND}} load docker-image cloudforge-api:latest --name {{.CLUSTER_NAME}}'
    - '{{.DOCKER}} build -t sample-app:latest ./sample-app'
    - '{{.KIND}} load docker-image sample-app:latest --name {{.CLUSTER_NAME}}'
```

The status checks look inside the kind node with `crictl`, not only at the local Docker images. An image on Windows is not automatically available to Kubernetes. `kind load docker-image` copies it into the node.

Both images must be present for the task to skip. If either `findstr` fails, Task rebuilds and reloads both images. That is slightly more work than necessary when only one image is missing, but it keeps the task simple and predictable.

Remember the caveat: this check proves the image names exist, not that they contain the latest source. After changing code, run `task --force build`.

### `deploy`

```yaml
deploy:
  desc: Helm install CloudForge and sample-app
  status:
    - '{{.HELM}} status cloudforge --namespace {{.NAMESPACE}} | findstr /i /c:"STATUS: deployed"'
    - '{{.HELM}} status sample-app --namespace cf-sample-app | findstr /i /c:"STATUS: deployed"'
  cmds:
    - '{{.HELM}} upgrade --install cloudforge platform/charts/cloudforge --namespace {{.NAMESPACE}} --create-namespace'
    - '{{.HELM}} upgrade --install sample-app platform/charts/app-template --namespace cf-sample-app --create-namespace --set ingress.host=sample-app.localhost'
```

`helm status` prints the release state. `findstr /i /c:"STATUS: deployed"` checks for the exact phrase. If the release is missing or in another state, the status check fails and Helm runs.

`helm upgrade --install` is the idempotent Helm command: upgrade if present, install if absent. `--create-namespace` creates the namespace on the first run. `--set ingress.host=sample-app.localhost` gives the sample app its own hostname.

After changing a chart, run `task --force deploy` so the new templates are applied.

### `test`

```yaml
test:
  desc: Run backend unit tests, lint, and type checks
  dir: backend
  cmds:
    - ruff check .
    - ruff format --check .
    - mypy app
    - pytest -v -m "not integration"
```

`dir: backend` runs every command from the `backend/` directory. That is why the commands use `.` and `app` instead of long relative paths.

The test task is independent of the cluster. It does not need Docker, kind, or Kubernetes. It is the fast feedback loop for backend changes.

### `e2e`

```yaml
e2e:
  desc: End-to-end smoke test against the running cluster
  cmds:
    - '{{.KUBECTL}} wait --namespace cloudforge-system --for=condition=Ready pod --all --timeout=120s'
    - '{{.KUBECTL}} wait --namespace cf-sample-app --for=condition=Ready pod --all --timeout=120s'
    - 'curl.exe --fail --silent --show-error --retry 10 --retry-delay 2 --retry-connrefused --resolve cloudforge.localhost:80:127.0.0.1 http://cloudforge.localhost/health | findstr /i /r /c:status.*healthy'
```

The full task repeats that curl pattern for `/readyz`, `/docs`, and the three sample-app URLs. The complete list is in the full Taskfile above.

The two `kubectl wait` commands make sure the Pods are Ready before the HTTP checks start. The six `curl.exe` commands cover the CloudForge API and the sample app. Each uses:

| Flag | Purpose |
|---|---|
| `--fail` | Treat HTTP 4xx and 5xx as failures. |
| `--silent --show-error` | Hide progress, but show real errors. |
| `--retry 10 --retry-delay 2` | Retry transient failures, including 503. |
| `--retry-connrefused` | Retry while the port is not accepting connections yet. |
| `--resolve host:80:127.0.0.1` | Send the hostname to localhost without editing the hosts file. |

The `findstr` checks prove the response body contains the expected text. The `> NUL` on the `/docs` check discards the HTML body; only the exit code matters.

### `aws:up`, `aws:down`, `demo`

These are placeholders for later checkpoints. They print a message and exit successfully. They do not touch the cluster.

### Why there are no `.ps1` helper files

Every command is a normal Windows program: `docker`, `kind`, `kubectl`, `helm`, `curl.exe`, and `findstr`. Task runs them through `cmd.exe`. There is no need for a separate PowerShell script, and fewer files means fewer places for a path or quoting bug to hide.

The one pre-existing `scripts/preflight.ps1` is a tool check, not part of the Taskfile deployment path.

### Quoting and escaping rules

| Situation | What to write |
|---|---|
| A whole command with Task variables | Wrap it in single quotes in YAML. |
| An argument with spaces | Use double quotes inside the command. |
| Docker's `{{.Names}}` format | Write `{{"{{"}}.Names{{"}}"}}` so Task emits literal braces. |
| A literal string for `findstr` | Use `/c:"text"`; it treats the text literally. |
| A regular expression for `findstr` | Use `/r /c:"pattern"`; the pattern is limited but sufficient for `status.*healthy`. |

---

## Section F — Revision questions for the Taskfile

These questions cover the Taskfile and the findstr fix. The Helm questions are in section 35.

### Questions

1. What does `status:` do in a Taskfile task?
2. Why does `findstr /x` fail on Windows when the string is present?
3. What is the difference between `helm install` and `helm upgrade --install`?
4. Why does `task up` fail with "node(s) already exist"?
5. How do you test a single task in isolation?
6. What does `task --dry` do? What does `--force` add?
7. Why use `docker ps` instead of `kind get clusters` for the cluster check?
8. What is idempotency?
9. Why is a warm `task up` under one second?
10. What is the difference between `deps:` and `cmds: - task:`?
11. Why does `task e2e` use `--retry`?
12. Why can `task e2e` see a 503 right after `task up`?
13. How do you force a task whose status check passes?
14. Why avoid `.ps1` helper files here?
15. What does `{{"{{"}}.Names{{"}}"}}` mean?
16. What does `task --summary build` show?
17. What does `$LASTEXITCODE` contain after a pipeline?
18. Why is `%ERRORLEVEL%` unreliable inside a compound `cmd` command?

### Short answers

1. It runs one or more commands before the task. If every command exits 0, Task skips the `cmds:`; if any exits non-zero, Task runs them.
2. `kind get clusters` writes CRLF line endings. `findstr /x` compares the whole line, so it sees `cloudforge\r` and does not match `cloudforge`.
3. `helm install` only installs and fails if the release name exists. `helm upgrade --install` upgrades an existing release or installs a missing one.
4. The cluster exists, but the status check incorrectly returned non-zero, so Task tried to create it again.
5. Run the task directly, for example `task build`, and check its status command and its observable result separately.
6. `--dry` prints what would run without executing it. `--force` ignores status checks, so `--dry --force` prints the commands even when the task is up to date.
7. `docker ps` reports the actual running container and supports a `status=running` filter. `kind get clusters` returns text whose line endings caused the exact-match bug.
8. Idempotency means running an operation repeatedly produces the same end state. The second run does not duplicate work.
9. Every task's status check exits 0, so Task skips all four command blocks. Only the checks run.
10. `deps:` runs dependencies before the task's own commands and may run them in parallel. `cmds: - task:` runs a task as an ordered step.
11. ingress-nginx can return a short-lived 503 while it programs a new route. Retries wait for that window instead of failing immediately.
12. The Pods can be Ready before the ingress controller has finished updating its configuration and endpoints.
13. Run `task --force <name>`, for example `task --force build`.
14. The commands are already native Windows programs, so a PowerShell wrapper adds files and quoting complexity without adding capability.
15. It is Task's way of emitting literal `{{` and `}}` around `.Names` for Docker's `--format` string.
16. The task description, the resolved variables, and the commands. It does not execute the task.
17. The exit code of the last native command in the pipeline.
18. `cmd.exe` expands `%ERRORLEVEL%` when it parses the whole line, before the first command runs, so it can report an older value.

---

## Section G — What we learned from the findstr bug

The bug looked like a Kubernetes problem. `task cluster` failed with "node(s) already exist", which sounds like kind or Docker was confused. The real problem was one layer earlier: a status check returned the wrong exit code. That is a useful reminder that the first error message is not always the cause.

**Windows line endings are part of the interface.** `kind get clusters` writes CRLF. `findstr /x` compares an exact line, and the carriage return can become part of that line when the input arrives through a pipe. The terminal hides the difference because `\r` only moves the cursor. Cross-platform tools have to treat line endings as data, not as an invisible detail. A substring match or a structured command avoids the problem entirely.

**Task uses `cmd.exe` on Windows, not bash.** The Taskfile commands are not shell scripts in the Linux sense. Quoting, pipes, environment variables, and exit codes follow `cmd.exe` rules. The same pipeline can behave differently in PowerShell, in Git Bash, and in `cmd.exe`. Test the command in the shell that will actually run it. For Task on Windows, that means `cmd.exe` or `task` itself.

**Status checks need their own tests.** The original check looked correct. It printed the cluster name, and the cluster was running. Only the exit code was wrong. A status check is a boolean, so test the boolean directly: run the command, then print `$LASTEXITCODE`. Do this before trusting the task that uses it. Isolating the check would have found the bug in seconds instead of after a failed cluster creation.

**The simplest fix wins.** `docker ps --filter ... | findstr /i` is easier to read than `findstr /x /c:"..."`, and it is more robust. It also expresses the real question: "is the control-plane container running?" A structured command that reports state is usually better than parsing human-readable text with an exact match.

**This is why CI often runs on Linux.** Many teams develop on Windows and run CI on Linux. That combination hides Windows-specific shell and line-ending bugs until a developer hits them locally. If a project supports Windows, test the Windows path on Windows. The Taskfile is a small example of a cross-platform automation surface that needed a platform-specific check.

### Before and after

| Before | After |
|---|---|
| `findstr /x /c:"cloudforge"` | `docker ps ... \| findstr /i cloudforge` |
| `task cluster` failed when the cluster existed | `task cluster` says "up to date" |
| `task up` tried to recreate the cluster | `task up` skips the existing cluster |
| Warm `task up` reran ingress, build, and deploy (23 seconds) | Warm `task up` skips all four tasks (0.67 seconds) |
| `task e2e` failed on the first 503 | `task e2e` retries and passes 6/6 |
| Debugging happened in the full pipeline | Each status check is tested in isolation |

### Rules for next time

1. Test the exact shell that will run the command.
2. Print the exit code, not only the output.
3. Prefer structured output over exact-line text matching.
4. Give every idempotent task a status check.
5. Test a warm run and a clean run.
6. When a pipeline fails, isolate the first failing step before changing anything else.

---

# ============================================================
# END OF NOTE 3
# ============================================================