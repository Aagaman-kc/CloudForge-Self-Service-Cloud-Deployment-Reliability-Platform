# ADR-0003: Amazon EKS and IRSA Architecture

- Status: Proposed
- Date: 2026-01-01

## Context

CloudForge currently demonstrates Kubernetes deployment on kind locally and k3s on AWS EC2.

A managed Kubernetes environment would provide a useful extension for demonstrating cloud-native operations and AWS workload identity.

The AWS account used for the current demonstration has Service Control Policy restrictions that prevent the planned EKS implementation.

## Decision

Document Amazon EKS as a future deployment target and use IAM Roles for Service Accounts (IRSA) as the intended workload identity mechanism.

This is an architectural design, not a claim that EKS has been deployed.

## Intended Architecture

1. Provision an EKS cluster.
2. Configure the cluster's OIDC identity provider.
3. Create an IAM role with a restricted trust policy.
4. Associate the role with a Kubernetes service account.
5. Allow authorized workloads to obtain temporary AWS credentials.
6. Grant only the AWS permissions required by each workload.

## Why IRSA?

IRSA allows Kubernetes workloads to use IAM roles without embedding long-lived AWS access keys in application containers.

## Security Considerations

- Restrict trust policies to the intended OIDC provider.
- Restrict the trusted namespace and service-account identity.
- Apply least-privilege IAM policies.
- Avoid storing long-lived AWS credentials in Git.
- Audit role permissions and workload access.

## Consequences

Positive:

- Better separation of workload identity and infrastructure identity.
- Temporary credentials instead of embedded access keys.
- Fine-grained AWS permissions for Kubernetes workloads.

Limitations:

- Requires an EKS environment and OIDC configuration.
- IAM trust relationships require careful configuration.
- Actual deployment and integration testing remain future work.

## Current Status

The current AWS demonstration uses k3s on EC2. EKS and IRSA remain documented future architecture.
