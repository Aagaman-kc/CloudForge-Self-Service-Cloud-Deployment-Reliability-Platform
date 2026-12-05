# ADR-0004: GitHub Actions OIDC for AWS Authentication

- Status: Proposed
- Date: 2026-01-01

## Context

A production CI/CD workflow may need permission to publish container images or interact with AWS infrastructure.

Long-lived AWS access keys stored as repository secrets create credential-management and rotation risks.

## Decision

Use GitHub Actions OpenID Connect (OIDC) as the intended authentication mechanism for future AWS CI/CD integration.

## Intended Workflow

1. A GitHub Actions workflow starts.
2. GitHub provides an OIDC identity token.
3. AWS STS validates the token against the configured identity provider.
4. AWS evaluates the IAM role trust policy.
5. The workflow receives temporary AWS credentials.
6. The workflow performs only authorized operations.

## Alternatives Considered

- Long-lived IAM access keys in GitHub Secrets.
- Manually managed deployment credentials.

## Security Benefits

- Avoids long-lived AWS access keys.
- Uses temporary credentials.
- Supports repository and workflow restrictions in IAM trust policies.
- Makes CI/CD identity easier to audit.

## Consequences

Positive:

- Reduced long-lived credential exposure.
- More controlled CI/CD permissions.
- Better alignment with cloud security practices.

Trade-offs:

- Requires an AWS OIDC identity provider.
- IAM trust policies must match the intended repository and workflow identity.
- AWS permissions must be carefully scoped.

## Current Status

This is a documented design for future AWS CI/CD integration. Do not treat it as an implemented deployment workflow unless the integration has been configured and tested.
