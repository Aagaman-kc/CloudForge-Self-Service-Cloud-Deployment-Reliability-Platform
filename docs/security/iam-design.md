# AWS IAM and workload identity design

This document defines the intended AWS identity model for CloudForge's EKS
chapter. It is a design, not proof that the AWS resources have been deployed.
Record applied Terraform and verification evidence separately in
[`iam-implementation.md`](./iam-implementation.md) when that work is complete.

## Goals and boundaries

- Do not store long-lived AWS access keys in GitHub, Kubernetes, Terraform
  variables, or developer shell configuration.
- Give each AWS-integrated workload its own role, bound to one Kubernetes
  service account.
- Keep CI, cluster, node, controller, and application permissions separate.
- Grant only the API actions and resource ARNs a component needs.
- Treat the development Helm values and Kubernetes Secrets as unsuitable for
  production credential storage.
- Keep the EKS environment disposable; retain Terraform state and its locking
  resources separately from resources destroyed after a demo.

The normal local/k3s path does not require AWS credentials. GitHub CI currently
runs tests and does not access AWS. AWS access is limited to the planned EKS
workflow and components that need AWS integrations.

## Identity map

| Principal | Identity mechanism | Intended permissions |
|---|---|---|
| Terraform operator/bootstrap | Short-lived AWS IAM Identity Center or another approved human federation session | Provision only the resources needed for the planned environment; no shared IAM user keys |
| GitHub Actions image publisher | GitHub OIDC federation to a dedicated IAM role | Push images to the named ECR repository or repositories |
| GitHub Actions infrastructure workflow, if enabled | GitHub OIDC federation to a separate role | Apply only the Terraform stack's required resources; use a separate, tightly controlled destroy path |
| EKS control plane | EKS cluster IAM role | EKS control-plane operations only |
| EKS worker nodes | Node-group IAM role | Node operations and image pulls from the required ECR repositories; not application AWS access |
| AWS Load Balancer Controller | IRSA role on its dedicated service account | Reconcile the AWS load-balancer resources it manages |
| External Secrets Operator, if used | IRSA role on its dedicated service account | Read only the named CloudForge Secrets Manager secret(s), and decrypt with the designated customer-managed key if applicable |
| CloudForge API | Dedicated service account; no AWS role by default | No AWS permissions unless a documented API feature requires them |

Do not attach application permissions to the node role. EKS nodes can provide
credentials to pods that are not configured for IRSA, so workloads must also
use IMDS restrictions and the cluster's supported pod-identity controls to
prevent access to node credentials.

## GitHub Actions to AWS: OIDC

Register GitHub's OIDC provider once in the AWS account, using audience
`sts.amazonaws.com`. A workflow that needs AWS requests a short-lived token;
AWS STS exchanges it for credentials only when both the token audience and
subject match the IAM role's trust policy.

Keep the AWS permissions narrow at the job level. Only the image-publishing or
infrastructure job should receive `id-token: write`; test and lint jobs do not
need it. Do not configure `AWS_ACCESS_KEY_ID` or `AWS_SECRET_ACCESS_KEY` as
GitHub secrets.

Example trust policy for a role used only by the protected `main` branch (replace
the placeholders with the actual GitHub owner and repository):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
          "token.actions.githubusercontent.com:sub": "repo:<OWNER>/<REPOSITORY>:ref:refs/heads/main"
        }
      }
    }
  ]
}
```

Use a different role and subject for each workflow purpose. For example, an
image-publishing role should be restricted to the publishing workflow's
protected branch or GitHub Environment, and its permissions should be limited
to the relevant ECR repository. If a GitHub Environment is used, its subject
takes the form
`repo:<OWNER>/<REPOSITORY>:environment:<ENVIRONMENT>`; protect that environment
with required reviewers and deployment branch restrictions. Do not use a
wildcard subject such as `repo:<OWNER>/<REPOSITORY>:*` for production roles.

An ECR publisher role should have only the required upload operations, such as
`ecr:GetAuthorizationToken` (which requires `"Resource": "*"`) and the image
layer upload and image-push actions scoped to the specific repository ARN.
It should not be able to delete repositories, alter repository policies, or
manage IAM. Image pulls by EKS nodes use the node role, not the CI publisher
role.

If GitHub Actions later runs Terraform, use a separate OIDC role from the
publisher. Terraform permissions are broader by nature and must be reviewed
against the actual modules and resources. Do not solve missing permissions by
granting `AdministratorAccess`; separate plan and apply, restrict who can
trigger apply, and keep the state bucket and lock table outside the disposable
cluster teardown.

## EKS workloads: IRSA

Enable the EKS cluster's OIDC issuer and associate its issuer with an IAM OIDC
provider in the same AWS account. IRSA exchanges the projected token for
short-lived STS credentials. Bind each IAM role to exactly one namespace and
service-account subject; do not use a namespace-wide or wildcard subject.

Example trust policy for the AWS Load Balancer Controller service account
(replace the account, OIDC provider ID, namespace, and service-account name):

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::<ACCOUNT_ID>:oidc-provider/oidc.eks.<REGION>.amazonaws.com/id/<OIDC_PROVIDER_ID>"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "oidc.eks.<REGION>.amazonaws.com/id/<OIDC_PROVIDER_ID>:aud": "sts.amazonaws.com",
          "oidc.eks.<REGION>.amazonaws.com/id/<OIDC_PROVIDER_ID>:sub": "system:serviceaccount:kube-system:aws-load-balancer-controller"
        }
      }
    }
  ]
}
```

Apply the AWS Load Balancer Controller permissions from the upstream policy
that matches the pinned controller release, and review its actions and resource
conditions before use. Do not silently substitute `AdministratorAccess` or
grant the controller's policy to worker nodes.

For any other AWS-integrated add-on (for example, the EBS CSI driver), create a
separate service account role and use the policy recommended for the pinned
add-on version. The default CloudForge API has no AWS role. If a future feature
needs AWS, document the API calls and resource scope first, then create a
dedicated role rather than extending a shared role.

## Database credentials and Secrets Manager

The committed `postgres.password` in
[`platform/charts/cloudforge/values.yaml`](../../platform/charts/cloudforge/values.yaml)
is a development-only value. The chart currently renders it into a Kubernetes
Secret. A Kubernetes Secret is not a substitute for keeping the source value
out of Git, and base64 encoding does not provide confidentiality.

For the EKS production design:

1. Store the database credential in AWS Secrets Manager. Use a customer-managed
   KMS key only when the deployment's key-management requirements call for one.
2. Install External Secrets Operator as a separately managed cluster component.
   Bind its service account, not the application or node role, to an IRSA role
   that can call `secretsmanager:GetSecretValue` on only the CloudForge
   database secret ARN. Add `kms:Decrypt` only for the specific KMS key when
   the secret uses a customer-managed key.
3. Use an `ExternalSecret` to materialize the required keys into a namespaced
   Kubernetes Secret consumed by PostgreSQL and the API. Restrict Kubernetes
   RBAC access to that Secret and enable EKS secret encryption at rest.
4. Configure the Helm chart to reference that pre-created Secret; production
   values must not contain the password and must not render a plaintext
   credential. Ensure secret values are not printed in Helm output, CI logs,
   Terraform plans, or application logs.
5. Rotate the credential in Secrets Manager and coordinate the database and
   consuming pods' reload/restart behavior. Verify rotation in the deployed
   environment rather than assuming environment variables update in place.

This integration is a target design, not currently implemented by the chart.
Before using the chart in production, add an explicit existing-secret/External
Secret reference path and ensure the production values cannot fall back to
`postgres.password`. Do not treat `helm --set` or a private values file as the
long-term secret-management solution.

## Terraform state and operator access

Use the planned S3 backend with versioning and public access blocked, plus
DynamoDB state locking. The backend bucket, lock table, and bootstrap resources
must not be in the routine EKS destroy target. Restrict state access to the
small set of human/automation principals that operate Terraform; state may
contain sensitive values even when application secrets are managed separately.

Human operators should use short-lived federated credentials with MFA and
role-based access. Avoid IAM user access keys. Keep provider region and account
selection explicit, and verify the target account before applying or
destroying infrastructure. A Budget alert is not a spending cap; review costs
and destroy temporary billable resources after the EKS demo.

## Required verification before calling this implemented

- Confirm GitHub OIDC trust rejects another repository, an unapproved branch,
  and tokens with the wrong audience.
- Confirm each EKS role trust policy accepts only its exact service-account
  subject and correct OIDC issuer.
- From a test pod, verify the intended role can perform its required action and
  cannot access an unrelated secret, ECR repository, or AWS service.
- Verify pods cannot obtain unintended node-role credentials.
- Render production Helm values and confirm no database password is present in
  rendered manifests, Terraform plans, or CI logs.
- Record role ARNs, policy revisions, Terraform apply output, and test evidence
  in `iam-implementation.md`; redact account-sensitive details where
  appropriate, and never record credentials or tokens.
