# Helm template context: `.Release`, `.Chart`, and `.Values`

Helm makes a template context available while rendering a chart. The leading
dot (`.`) is the current context, and built-in objects such as `.Release`,
`.Chart`, `.Values`, `.Capabilities`, and `.Files` are available from it.
`.Release` is not a setting in `values.yaml` or a field in `Chart.yaml`: Helm
populates it for each render.

## What `.Release` contains

The commonly used release fields are:

| Field | Meaning |
|---|---|
| `.Release.Name` | The name of this Helm release |
| `.Release.Namespace` | The namespace associated with this release |
| `.Release.Service` | The release manager; normally the string `Helm` |
| `.Release.Revision` | The release revision; the first install is revision 1 and upgrades increment it |
| `.Release.IsInstall` | `true` when Helm is rendering an install |
| `.Release.IsUpgrade` | `true` when Helm is rendering an upgrade |

These are Helm-provided values, not chart values that the chart author defines.
For example, `.Release.Name` comes from the release name in the Helm command,
and `.Release.Namespace` comes from `--namespace` (or Helm's default namespace
if none is specified).

## Example command

```powershell
helm install sample-app platform/charts/app-template `
  --namespace cf-sample-app `
  --set ingress.host=sample-app.localhost
```

During this install, templates see values equivalent to:

```text
.Release.Name      = sample-app
.Release.Namespace = cf-sample-app
.Release.Service   = Helm
.Release.Revision  = 1
.Release.IsInstall = true
.Release.IsUpgrade = false
```

An upgrade of that installed release renders with `IsInstall` false,
`IsUpgrade` true, and a higher revision. `helm upgrade --install` renders as an
install when the release does not exist and as an upgrade when it does.
`helm template` renders locally and does not create or change an installed
release; it uses the release name and render options supplied to that command.

## How CloudForge's chart uses the context

In [`_helpers.tpl`](../../platform/charts/app-template/templates/_helpers.tpl),
the chart defines reusable helpers. Its `app-template.fullname` helper uses
`.Release.Name` and `.Values.app.name`:

```gotemplate
{{- if contains .Values.app.name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name .Values.app.name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
```

The `contains` function checks whether the app name is a substring of the
release name. With the chart's current default,
[`values.yaml`](../../platform/charts/app-template/values.yaml) sets
`app.name` to `sample-app`:

- Release `sample-app`, app name `sample-app` → `sample-app` (no duplicate).
- Release `my-release`, app name `sample-app` → `my-release-sample-app`.
- Release `my-release`, app name `sarahs-todo-app` → `my-release-sarahs-todo-app`.

The check is a substring test, not an equality test. A release name that
contains the app name anywhere will use the release name by itself. The helper
then truncates the result to 63 characters and removes a trailing hyphen.

The chart's label helper also uses release and chart metadata:

```yaml
app.kubernetes.io/instance: {{ .Release.Name }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version }}
```

For the example install, those labels identify the instance as `sample-app`,
the manager as `Helm`, and the chart as `app-template-0.1.0`. In contrast,
`.Values.app.name` comes from the chart's values (or a `--set` override), and
`.Chart.Name` and `.Chart.Version` come from `Chart.yaml`.

The release namespace is also known to Helm, but templates do not need to put
`metadata.namespace` on every namespaced object. Helm creates namespaced
resources in the release namespace when no explicit namespace is rendered.
Use `.Release.Namespace` in a template when the namespace itself must appear in
the rendered manifest or application configuration. Cluster-scoped resources
do not belong to a namespace.

## `.Release` versus `.Chart` versus `.Values`

| Context | Source | Example for this chart |
|---|---|---|
| `.Release.*` | Helm command and release state | `.Release.Name` is `sample-app` |
| `.Chart.*` | `Chart.yaml` | `.Chart.Name` is `app-template`; `.Chart.Version` is `0.1.0` |
| `.Values.*` | `values.yaml`, parent values, and command-line overrides | `.Values.app.name` is `sample-app`; `.Values.ingress.host` can be overridden |

They answer different questions:

- `.Release.Name`: What is this installation/release called?
- `.Chart.Name`: Which chart is being rendered?
- `.Values.app.name`: What application name did the chart configuration specify?

For example:

```powershell
helm install my-release platform/charts/app-template `
  --set app.name=sarahs-todo-app
```

Here, the release is `my-release`, the chart is still `app-template`, and the
configured app name is `sarahs-todo-app`. The full-name helper combines the
release and app names as `my-release-sarahs-todo-app`.

## Namespace behavior

`--namespace cf-sample-app` associates the Helm release with that namespace and
Helm deploys namespaced resources there. The namespace does not have to be
repeated in each template's `metadata`. A template can still use
`.Release.Namespace` when it needs to render the namespace explicitly, such as
in a ConfigMap value or a cross-resource reference.

## Install/upgrade conditionals

Templates can branch on `.Release.IsInstall` or `.Release.IsUpgrade`, but use
this sparingly. A manifest rendered only on install may not be updated later,
and a one-time initialization task needs deliberate retry and failure behavior.
CloudForge does not currently use these flags in its chart helpers.

## Inspecting the rendered values

Render the chart locally to inspect the actual manifests without installing
anything:

```powershell
helm template sample-app platform/charts/app-template `
  --namespace cf-sample-app `
  --set ingress.host=sample-app.localhost
```

The output includes fields that the chart actually renders, such as the
instance and managed-by labels. To inspect every release field, temporarily
add a small ConfigMap template that emits the six values from the table above,
then render it with `helm template --show-only`. Remove that temporary template
afterward; do not keep debug resources in the deployable chart.
