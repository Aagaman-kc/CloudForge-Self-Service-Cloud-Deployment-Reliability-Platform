# CloudForge AWS Infrastructure Verification

## 1. Overview

D5 provisions a three-node k3s cluster on AWS EC2 using Terraform and cloud-init.

The target topology is:

- One k3s server node.
- Two k3s agent nodes.
- One security group shared by the cluster nodes.

The documented AWS region is `ap-southeast-2` (Sydney).

## 2. Prerequisites

- AWS CLI installed and configured.
- Terraform installed.
- An AWS account with the required EC2 permissions.
- An EC2 key pair.
- An approved AMI for the selected region.
- A reviewed security-group configuration.

## 3. Provisioning

Navigate to:

```powershell
cd infra/terraform/envs/aws-demo
```

Initialize Terraform:

```powershell
terraform init
```

Validate the configuration:

```powershell
terraform validate
```

Review the planned changes:

```powershell
terraform plan
```

Provision the resources:

```powershell
terraform apply
```

## 4. Retrieve Outputs

```powershell
terraform output
```

Retrieve the server public IP:

```powershell
$SERVER_IP = terraform output -raw server_public_ip
```

## 5. Verify the Cluster

After cloud-init completes and the agents have joined, configure kubeconfig using the procedure in the D5 implementation note.

Then run:

```powershell
kubectl get nodes -o wide
```

Expected topology:

| Node role | Expected count |
|---|---:|
| k3s server | 1 |
| k3s agents | 2 |
| Total | 3 |

All three nodes should eventually report `Ready`.

Node names can vary depending on hostname configuration.

## 6. AWS Account Restrictions

The AWS environment used during development had Service Control Policy restrictions.

Documented constraints included:

- `ec2:DescribeImages` access denied.
- SSM parameter lookup restrictions.
- Region restrictions for resource creation.
- Instance eligibility and pricing constraints.
- EKS operations restricted by account policy.

The Terraform configuration uses an approved region and a known AMI ID for the documented environment.

AMI IDs are region-specific and can become outdated. Verify the AMI before reusing the configuration.

## 7. Security Considerations

The demo security-group configuration must not automatically be treated as production-ready.

Before production use:

- Restrict SSH ingress.
- Restrict Kubernetes API ingress.
- Review public HTTP and HTTPS exposure.
- Protect the k3s token.
- Protect Terraform state.
- Avoid committing private keys or kubeconfig files.
- Review EC2 metadata-service settings.

## 8. Cleanup

Run:

```powershell
terraform destroy
```

Verify that the instances have terminated.

Do not remove Terraform state before confirming that managed resources have been destroyed.

AWS charges may also arise from storage, public IPv4 addresses, data transfer, and other resources. Verify billing after cleanup.
