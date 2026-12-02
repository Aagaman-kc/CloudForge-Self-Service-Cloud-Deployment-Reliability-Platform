# Note 6 — D5: Terraform + Cloud-Init for a 3-Node k3s Cluster on AWS

> **Project:** CloudForge  
> **Milestone:** D5 — Cloud infrastructure provisioning  
> **Goal:** Provision a three-node Kubernetes cluster on AWS using Terraform and cloud-init.  
> **Environment:** AWS ap-southeast-2 (Sydney), Amazon Linux 2023, EC2, k3s.  
> **Local machine:** Windows + PowerShell.

---

# Table of Contents

1. [D5 Overview](#1-d5-overview)
2. [The Mental Model](#2-the-mental-model)
3. [Architecture](#3-architecture)
4. [Project Directory Structure](#4-project-directory-structure)
5. [Terraform Configuration](#5-terraform-configuration)
6. [Cloud-Init Bootstrap Scripts](#6-cloud-init-bootstrap-scripts)
7. [AWS Errors and Their Solutions](#7-aws-errors-and-their-solutions)
8. [Complete Deployment Workflow](#8-complete-deployment-workflow)
9. [Verify the Kubernetes Cluster](#9-verify-the-kubernetes-cluster)
10. [Connect kubectl from Windows](#10-connect-kubectl-from-windows)
11. [Destroy AWS Resources](#11-destroy-aws-resources)
12. [Important Lessons](#12-important-lessons)
13. [Interview Preparation](#13-interview-preparation)
14. [Git Commit and Repository Hygiene](#14-git-commit-and-repository-hygiene)
15. [D6 — What's Next?](#15-d6--whats-next)
16. [Final D5 Summary](#16-final-d5-summary)

---

# 1. D5 Overview

## 1.1 What is D5?

In the previous CloudForge milestones, we built and tested our platform locally using Kubernetes through `kind`.

D5 takes the next step: we provision real cloud infrastructure on AWS.

The objective is to demonstrate that CloudForge is not limited to a local Kubernetes environment.

We want to prove that the same platform architecture can run on:

- Local Kubernetes using kind.
- A real Kubernetes cluster using k3s on AWS EC2.
- Potentially Amazon EKS in a future milestone.

The important idea is portability.

Our application deployment layer should not need to be completely redesigned just because the underlying Kubernetes infrastructure changes.

## 1.2 What are we building?

We are provisioning:

- 1 k3s server node.
- 2 k3s agent nodes.
- 1 AWS security group.
- 3 EC2 instances.
- Cloud-init scripts to install and configure k3s automatically.
- Terraform configuration to manage the infrastructure.

The expected result is a working three-node Kubernetes cluster.

## 1.3 Why does this matter?

| Previous milestones | D5 |
|---|---|
| Kubernetes on local machine | Kubernetes on AWS |
| kind cluster | k3s cluster |
| Local infrastructure | Real EC2 infrastructure |
| Manual environment setup | Terraform automation |
| Local deployment proof | Cloud deployment proof |

The progression is:

```text
D1–D4
  Local Kubernetes
       |
       v
D5
  AWS EC2 + k3s
       |
       v
D6
  Final demonstration and documentation
       |
       v
Future
  Amazon EKS
```

## 1.4 Expected outcome

The intended workflow is:

```text
terraform init
      |
      v
terraform validate
      |
      v
terraform plan
      |
      v
terraform apply
      |
      v
AWS creates 3 EC2 instances
      |
      v
cloud-init installs k3s
      |
      v
Agents join the server
      |
      v
kubectl get nodes
      |
      v
3 Kubernetes nodes become Ready
```

After testing:

```text
terraform destroy
      |
      v
AWS resources are removed
```

**Important cost warning:** Do not assume the whole session costs exactly $0.10. Actual charges depend on instance pricing, storage, public IPv4 addresses, data transfer, account eligibility, and how long resources remain allocated. Always check AWS Billing and verify that resources have been terminated.

---

# 2. The Mental Model

Before looking at the Terraform files, understand the two technologies responsible for this deployment.

## 2.1 What is Terraform?

Terraform is an Infrastructure as Code (IaC) tool.

Infrastructure as Code means defining cloud infrastructure using configuration files instead of manually creating every resource through a web console.

For example, instead of manually:

1. Opening AWS.
2. Creating a security group.
3. Configuring firewall rules.
4. Launching three EC2 instances.
5. Selecting an AMI.
6. Configuring instance types.

We describe those resources in Terraform files.

Terraform then communicates with AWS APIs and creates the infrastructure.

### Terraform workflow

```text
Terraform configuration (.tf files)
              |
              v
        terraform plan
              |
              v
    Terraform calculates changes
              |
              v
        terraform apply
              |
              v
       AWS API requests
              |
              v
       AWS resources created
              |
              v
       terraform.tfstate
```

### What is terraform.tfstate?

`terraform.tfstate` is Terraform's state file.

It records information about resources Terraform manages, including their IDs and attributes.

For example:

```text
Terraform knows:

Security Group:
  sg-xxxxxxxx

EC2 Server:
  i-xxxxxxxx

Agent 1:
  i-xxxxxxxx

Agent 2:
  i-xxxxxxxx
```

Terraform uses this information to understand the relationship between the configuration and the real infrastructure.

**Very important:**

- Do not manually delete the state file while resources still exist.
- Do not commit state files to Git.
- Keep backups of important state.
- For team or production environments, use a remote state backend with appropriate locking and access controls.

If the state file disappears, Terraform may no longer know which resources it created.

That does not mean the AWS resources have disappeared.

They may continue running and generating charges.

## 2.2 Important Terraform commands

| Command | Purpose |
|---|---|
| `terraform init` | Initializes Terraform and downloads providers |
| `terraform fmt` | Formats Terraform configuration |
| `terraform validate` | Checks configuration syntax and consistency |
| `terraform plan` | Shows proposed infrastructure changes |
| `terraform apply` | Applies the proposed changes |
| `terraform output` | Displays configured outputs |
| `terraform state list` | Lists resources tracked in state |
| `terraform destroy` | Destroys resources managed by the current state |

A useful way to remember them:

```text
init      = Prepare
fmt       = Format
validate  = Check
plan      = Preview
apply     = Create or update
output    = Inspect outputs
destroy   = Remove
```

## 2.3 What is cloud-init?

Terraform creates the EC2 instances.

But creating an EC2 instance does not automatically install Kubernetes.

We need a way to configure each machine after it starts.

That is where cloud-init comes in.

Cloud-init is an initialization system commonly used by cloud virtual machines.

On supported Linux images, it can execute startup instructions supplied through EC2 user data.

For our project, we use it to:

- Install k3s on the server.
- Wait for the Kubernetes API to become ready.
- Install Helm.
- Configure the kubeconfig.
- Install k3s agents.
- Connect the agents to the server.

This avoids manually connecting to all three EC2 instances and repeating installation commands.

## 2.4 Terraform vs cloud-init

These technologies have different responsibilities.

| Terraform | Cloud-init |
|---|---|
| Creates EC2 instances | Configures the operating system |
| Creates security groups | Installs k3s |
| Configures networking | Installs Helm |
| Selects AMIs | Joins agents to the cluster |
| Manages infrastructure lifecycle | Bootstraps machines on first boot |

Remember:

**Terraform creates the machines. Cloud-init prepares the machines.**

---

# 3. Architecture

## 3.1 High-level architecture

```text
                 YOUR WINDOWS LAPTOP
                 -------------------
                 Terraform CLI
                 AWS CLI
                 SSH
                 kubectl
                       |
                       |
                 AWS APIs / SSH
                       |
                       v
              AWS ap-southeast-2
              -------------------
                       |
                       |
                Security Group
                       |
          +------------+------------+
          |            |            |
          v            v            v
      EC2 Server   EC2 Agent 1  EC2 Agent 2
          |            |            |
          |            |            |
       k3s server   k3s agent   k3s agent
          |            |            |
          +------------+------------+
                       |
                       v
                Kubernetes Cluster
                       |
                       v
                 kubectl get nodes
```

## 3.2 Why three nodes?

We use:

| Node | Role | Responsibility |
|---|---|---|
| k3s-server | Server | Runs the Kubernetes control plane |
| k3s-agent-1 | Agent | Runs application workloads |
| k3s-agent-2 | Agent | Runs application workloads |

The server is responsible for managing the cluster.

The agents join the server and provide additional capacity for workloads.

For this demonstration, we use a single-server k3s setup.

This is not a highly available control plane. If the server becomes unavailable, the cluster's control-plane functionality is affected.

## 3.3 Important ports

| Port | Protocol | Purpose |
|---|---|---|
| 22 | TCP | SSH access |
| 80 | TCP | HTTP |
| 443 | TCP | HTTPS |
| 6443 | TCP | Kubernetes API |
| All ports between cluster members | All | Inter-node communication |

The security group controls which network traffic can reach the instances.

**Security warning:** The original demonstration configuration allows SSH and Kubernetes API access from `0.0.0.0/0`. This exposes those ports to the entire internet.

For a real deployment:

- Restrict SSH to your own public IP.
- Restrict Kubernetes API access to trusted networks.
- Do not expose the Kubernetes API publicly unless necessary.
- Use private networking or a VPN where possible.
- Use a strong, unique k3s token.
- Avoid putting secrets directly into Terraform configuration or source control.

The broad rules below reproduce the original demo setup. They should not be treated as production security defaults.

---

# 4. Project Directory Structure

Our Terraform project uses a reusable module.

```text
CloudForge/
│
├── infra/
│   └── terraform/
│       │
│       ├── modules/
│       │   └── compute/
│       │       ├── main.tf
│       │       ├── variables.tf
│       │       ├── outputs.tf
│       │       ├── cloud-init-server.sh
│       │       └── cloud-init-agent.sh
│       │
│       └── envs/
│           └── aws-demo/
│               ├── providers.tf
│               ├── main.tf
│               └── outputs.tf
│
├── docs/
│   └── aws-verification.md
│
└── .gitignore
```

## 4.1 What is a Terraform module?

A module is a reusable collection of Terraform configuration files.

Our `compute` module defines how to create:

- A security group.
- One k3s server.
- Two k3s agents.
- The required outputs.

The `aws-demo` environment calls that module and provides its configuration.

This separation is useful because the same module can be reused in different environments.

For example:

```text
compute module
      |
      +---- Development environment
      |
      +---- Staging environment
      |
      +---- Production environment
```

The infrastructure logic stays in one place.

The environment-specific values are passed into the module.

---

# 5. Terraform Configuration

We will now build each file.

## 5.1 providers.tf

Location:

`infra/terraform/envs/aws-demo/providers.tf`

```hcl
terraform {
  required_version = ">= 1.5"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = "ap-southeast-2"
}
```

### Explanation

`required_version` specifies the minimum Terraform version.

`required_providers` tells Terraform which provider it needs.

The AWS provider allows Terraform to communicate with AWS APIs.

```hcl
source = "hashicorp/aws"
```

This identifies the official AWS provider.

```hcl
version = "~> 5.0"
```

This constrains the provider to the compatible 5.x version range.

```hcl
region = "ap-southeast-2"
```

This selects the Sydney AWS region.

**Why Sydney?**

Our AWS account encountered organization-level Service Control Policy restrictions when using other regions.

The working configuration used `ap-southeast-2`.

The region is an account-specific constraint, not a universal AWS requirement.

## 5.2 main.tf — Environment configuration

Location:

`infra/terraform/envs/aws-demo/main.tf`

```hcl
module "compute" {
  source = "../../modules/compute"

  cluster_name     = "cloudforge"
  instance_type    = "t3.small"
  key_name         = "my-aws-key"
  allowed_ssh_cidr = "0.0.0.0/0"
}
```

### Explanation

This file calls the reusable `compute` module.

```hcl
source = "../../modules/compute"
```

The path tells Terraform where the module is located.

```hcl
cluster_name = "cloudforge"
```

This is the name prefix used for the AWS resources.

```hcl
instance_type = "t3.small"
```

This selects the EC2 instance type.

```hcl
key_name = "my-aws-key"
```

This refers to an existing AWS EC2 key pair.

```hcl
allowed_ssh_cidr = "0.0.0.0/0"
```

This allows SSH connections from any IPv4 address.

For safer use, replace it with your own public IP in CIDR notation, such as:

```hcl
allowed_ssh_cidr = "YOUR_PUBLIC_IP/32"
```

Do not use a placeholder literally.

### Important Terraform concept: module inputs

The environment passes values into the module.

This is why changing the module's default does not necessarily change the final instance type.

For example:

```hcl
# Module default
variable "instance_type" {
  type    = string
  default = "t3.small"
}
```

But the caller passes:

```hcl
instance_type = "t3.medium"
```

The caller's explicit value wins.

Remember:

- Module default = fallback value.
- Caller argument = explicit value.
- Explicit caller argument overrides the default.

## 5.3 outputs.tf — Environment outputs

Location:

`infra/terraform/envs/aws-demo/outputs.tf`

```hcl
output "server_public_ip" {
  description = "Public IP of the k3s server"
  value       = module.compute.server_public_ip
}

output "agent_public_ips" {
  description = "Public IPs of the agent nodes"
  value       = module.compute.agent_public_ips
}

output "kubeconfig_hint" {
  description = "Command to fetch kubeconfig"
  value       = "ssh ec2-user@${module.compute.server_public_ip} 'cat /home/ec2-user/k3s.yaml'"
}
```

### What are Terraform outputs?

Outputs expose useful information after Terraform creates resources.

For example, we need the server's public IP to connect through SSH.

Instead of manually searching for the IP in the AWS console, Terraform displays it.

After deployment:

```powershell
terraform output
```

You should see the server IP and agent IPs.

## 5.4 variables.tf — Compute module inputs

Location:

`infra/terraform/modules/compute/variables.tf`

```hcl
variable "cluster_name" {
  description = "Name prefix for all resources"
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type"
  type        = string
  default     = "t3.small"
}

variable "key_name" {
  description = "EC2 key pair name for SSH"
  type        = string
}

variable "allowed_ssh_cidr" {
  description = "CIDR allowed to SSH"
  type        = string
  default     = "0.0.0.0/0"
}

variable "k3s_token" {
  description = "Shared secret for k3s cluster join"
  type        = string
  default     = "cloudforge-k3s-token"
  sensitive   = true
}
```

### Explanation

Variables make a module configurable.

Without variables, we would have to hardcode values throughout the module.

For example:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.small"
}
```

This allows the environment to choose the instance type.

### What does sensitive mean?

```hcl
sensitive = true
```

This tells Terraform to treat the variable as sensitive in its normal output.

It does not automatically encrypt every copy of the value or prevent it from appearing in state or user data.

**Important:** The default k3s token above is only for reproducing the original demo. Use a unique, randomly generated secret for real deployments. Do not commit production tokens to Git.

## 5.5 main.tf — Compute module

Location:

`infra/terraform/modules/compute/main.tf`

```hcl
# Hardcoded AMI for the restricted AWS account.
# This AMI ID is specific to the Sydney region and may change over time.

resource "aws_security_group" "k3s" {
  name        = "${var.cluster_name}-k3s-sg"
  description = "k3s cluster: API, HTTP/HTTPS, SSH, inter-node"

  ingress {
    description = "Kubernetes API"
    from_port   = 6443
    to_port     = 6443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTP"
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "HTTPS"
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    description = "SSH"
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = [var.allowed_ssh_cidr]
  }

  ingress {
    description = "Inter-node communication"
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    self        = true
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }

  tags = {
    Name    = "${var.cluster_name}-k3s-sg"
    Cluster = var.cluster_name
  }
}

resource "aws_instance" "k3s_server" {
  ami                    = "ami-00edab338ef6a6c20"
  instance_type          = var.instance_type
  vpc_security_group_ids = [aws_security_group.k3s.id]
  key_name               = var.key_name

  user_data = templatefile("${path.module}/cloud-init-server.sh", {
    k3s_token = var.k3s_token
  })

  tags = {
    Name    = "${var.cluster_name}-server"
    Role    = "k3s-server"
    Cluster = var.cluster_name
  }
}

resource "aws_instance" "k3s_agent" {
  count                  = 2
  ami                    = "ami-00edab338ef6a6c20"
  instance_type          = var.instance_type
  vpc_security_group_ids = [aws_security_group.k3s.id]
  key_name               = var.key_name

  user_data = templatefile("${path.module}/cloud-init-agent.sh", {
    k3s_token = var.k3s_token
    server_ip = aws_instance.k3s_server.private_ip
  })

  tags = {
    Name    = "${var.cluster_name}-agent-${count.index + 1}"
    Role    = "k3s-agent"
    Cluster = var.cluster_name
  }

  depends_on = [aws_instance.k3s_server]
}
```

### Understanding the security group

The security group acts like a virtual firewall for the EC2 instances.

The `ingress` blocks define incoming traffic.

The `egress` block defines outgoing traffic.

For example:

```hcl
ingress {
  from_port   = 6443
  to_port     = 6443
  protocol    = "tcp"
  cidr_blocks = ["0.0.0.0/0"]
}
```

This allows incoming TCP traffic on port 6443.

Port 6443 is used by the Kubernetes API server.

### Understanding the server resource

```hcl
resource "aws_instance" "k3s_server"
```

This creates one EC2 instance.

The instance uses:

- The selected AMI.
- The configured instance type.
- The security group.
- The existing EC2 key pair.
- The server cloud-init script.

### Understanding the agent resource

```hcl
resource "aws_instance" "k3s_agent" {
  count = 2
}
```

The `count` argument creates two copies of the resource.

Terraform creates:

```text
aws_instance.k3s_agent[0]
aws_instance.k3s_agent[1]
```

The agents receive the server's private IP address.

```hcl
server_ip = aws_instance.k3s_server.private_ip
```

This is important because the server and agents communicate inside the same AWS network.

### What does depends_on do?

```hcl
depends_on = [aws_instance.k3s_server]
```

This establishes a Terraform resource dependency.

Terraform creates the server instance before creating the agent instances.

However, it does not mean the server's cloud-init script has completed.

That is why the agent script separately waits for the Kubernetes API to become reachable.

## 5.6 outputs.tf — Compute module

Location:

`infra/terraform/modules/compute/outputs.tf`

```hcl
output "server_public_ip" {
  value = aws_instance.k3s_server.public_ip
}

output "server_private_ip" {
  value = aws_instance.k3s_server.private_ip
}

output "agent_public_ips" {
  value = aws_instance.k3s_agent[*].public_ip
}

output "security_group_id" {
  value = aws_security_group.k3s.id
}
```

### Explanation

These outputs expose information from the resources.

For example:

```hcl
aws_instance.k3s_server.public_ip
```

Returns the public IP of the server.

The expression:

```hcl
aws_instance.k3s_agent[*].public_ip
```

uses Terraform's splat expression.

It collects the public IP of every agent instance into a list.

---

# 6. Cloud-Init Bootstrap Scripts

Now that Terraform can create the EC2 instances, we need to install Kubernetes.

We use two separate scripts:

1. `cloud-init-server.sh`
2. `cloud-init-agent.sh`

The server and agents have different responsibilities.

## 6.1 cloud-init-server.sh

Location:

`infra/terraform/modules/compute/cloud-init-server.sh`

```bash
#!/bin/bash
set -eux

# Install k3s in server mode.
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server \
  --write-kubeconfig-mode 644 \
  --token ${k3s_token} \
  --tls-san $(curl -s http://169.254.169.254/latest/meta-data/public-ipv4) \
  --node-name k3s-server" sh -

echo "Waiting for k3s to become ready..."

until kubectl get nodes 2>/dev/null | grep -q "Ready"; do
  sleep 5
done

echo "k3s server is ready"

# Install Helm.
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# Copy kubeconfig for the ec2-user.
cp /etc/rancher/k3s/k3s.yaml /home/ec2-user/k3s.yaml

chown ec2-user:ec2-user /home/ec2-user/k3s.yaml

echo "Server bootstrap completed"
```

### Explanation

#### Step 1: Start the script

```bash
#!/bin/bash
```

This tells Linux to execute the script using Bash.

#### Step 2: Enable strict execution options

```bash
set -eux
```

These options mean:

- `-e`: Exit if a command fails.
- `-u`: Treat unset variables as errors.
- `-x`: Print commands while executing them.

This makes troubleshooting easier.

#### Step 3: Install k3s

```bash
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server ..." sh -
```

This downloads and executes the official k3s installation script.

The `server` argument tells k3s to run in server mode.

#### Step 4: Configure the Kubernetes API certificate

```bash
--tls-san $(curl -s http://169.254.169.254/latest/meta-data/public-ipv4)
```

The EC2 instance metadata service provides information about the instance.

Here, we retrieve its public IPv4 address.

`--tls-san` adds that address as a Subject Alternative Name in the Kubernetes API certificate.

This matters because our laptop will connect to the API using the server's public IP.

Without the correct certificate SAN, TLS verification may fail.

#### Step 5: Configure the cluster token

```bash
--token ${k3s_token}
```

The token is shared with the agent nodes.

It allows the agents to authenticate when joining the cluster.

Treat it as a secret.

#### Step 6: Wait for Kubernetes

```bash
until kubectl get nodes 2>/dev/null | grep -q "Ready"; do
  sleep 5
done
```

The script repeatedly checks whether the server node becomes Ready.

It sleeps for five seconds between checks.

This prevents the script from continuing immediately while Kubernetes is still starting.

For a more robust production bootstrap, use a bounded timeout and log failures rather than waiting forever.

#### Step 7: Install Helm

```bash
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash
```

Helm is a Kubernetes package manager.

It helps install and manage applications using Helm charts.

We use Helm elsewhere in CloudForge.

#### Step 8: Copy kubeconfig

```bash
cp /etc/rancher/k3s/k3s.yaml /home/ec2-user/k3s.yaml
```

k3s stores its default kubeconfig at:

```text
/etc/rancher/k3s/k3s.yaml
```

We copy it into the ec2-user home directory so we can retrieve it through SSH.

The file contains cluster credentials. Protect it and do not commit it to Git.

**Security note:** The original script uses kubeconfig mode `644` and copies the file to the user's home directory. A kubeconfig contains sensitive credentials. For a real environment, use restrictive permissions and carefully manage who can read it.

## 6.2 cloud-init-agent.sh

Location:

`infra/terraform/modules/compute/cloud-init-agent.sh`

```bash
#!/bin/bash
set -eux

echo "Waiting for k3s server at ${server_ip}:6443..."

until curl -k -s https://${server_ip}:6443 > /dev/null 2>&1; do
  sleep 5
done

echo "Server API is reachable"

curl -sfL https://get.k3s.io | \
  K3S_URL="https://${server_ip}:6443" \
  K3S_TOKEN="${k3s_token}" \
  INSTALL_K3S_EXEC="agent --node-name $(hostname)" sh -

echo "Agent joined the cluster"
```

### Explanation

#### Step 1: Wait for the server

```bash
until curl -k -s https://${server_ip}:6443 > /dev/null 2>&1; do
  sleep 5
done
```

The agent needs to communicate with the Kubernetes API server.

The server runs on port 6443.

The agent repeatedly checks whether that endpoint is reachable.

The `-k` option tells curl to skip certificate verification for this readiness check.

It is used here only as a connectivity check. It should not be copied into application-level security practices.

#### Step 2: Configure the server URL

```bash
K3S_URL="https://${server_ip}:6443"
```

This tells the agent which server to join.

We use the server's private IP because both machines are in the same AWS network.

#### Step 3: Provide the token

```bash
K3S_TOKEN="${k3s_token}"
```

The token must match the token configured on the server.

Without the correct token, the agent cannot authenticate and join.

#### Step 4: Install in agent mode

```bash
INSTALL_K3S_EXEC="agent --node-name $(hostname)"
```

This installs k3s as an agent rather than a server.

The hostname becomes the node name.

## 6.3 Server and agent comparison

| Server | Agent |
|---|---|
| Runs k3s server mode | Runs k3s agent mode |
| Hosts the control plane | Joins the cluster |
| Provides the Kubernetes API | Connects to the Kubernetes API |
| Creates the cluster token | Uses the same token |
| Installs Helm | Does not install Helm in this script |

### Important concept

The server must become reachable before the agents can join.

Terraform's `depends_on` handles resource creation order.

The agent's `until curl` loop handles service readiness.

These are two different kinds of dependency.

---

# 7. AWS Errors and Their Solutions

This section documents the real problems encountered during D5.

The errors were not all Terraform syntax problems.

Some came from AWS account restrictions, some from instance eligibility, and others from Windows PowerShell file handling.

Understanding these failures is valuable because real infrastructure work often involves constraints outside the Terraform code itself.

## Error 1 — ec2:DescribeImages denied by SCP

### Error

```text
api error UnauthorizedOperation:

You are not authorized to perform this operation.

ec2:DescribeImages

with an explicit deny in a service control policy
```

### Cause

We initially tried to use a Terraform AMI data source.

For example:

```hcl
data "aws_ami" "amazon_linux" {
  most_recent = true

  owners = ["amazon"]

  filter {
    name   = "name"
    values = ["al2023-ami-*-x86_64"]
  }
}
```

Terraform uses the AWS API operation `ec2:DescribeImages` to discover matching AMIs.

Our account's Service Control Policy blocked that operation.

### What is an SCP?

SCP stands for Service Control Policy.

It is an AWS Organizations policy that controls the maximum permissions available to accounts or organizational units.

An SCP can deny an operation even when an IAM identity policy appears to allow it.

### Fix

We removed the AMI data source and used a known AMI ID.

```hcl
resource "aws_instance" "k3s_server" {
  ami = "ami-00edab338ef6a6c20"
}
```

The same AMI was used for the agents.

### Important lesson

Hardcoding an AMI is a workaround for this restricted demonstration.

It is not the preferred long-term production pattern.

AMI IDs are region-specific and can become outdated.

For production, use a supported discovery mechanism or an approved AMI supplied through configuration.

---

## Error 2 — ssm:GetParameter also denied

### Cause

We attempted to use AWS Systems Manager Parameter Store to retrieve the latest Amazon Linux AMI.

That approach was also blocked by the account's SCP restrictions.

### Fix

We used the known AMI ID directly.

### How to find an AMI manually

AWS Console:

```text
AWS Console
    |
    v
EC2
    |
    v
AMIs
    |
    v
Public images
    |
    v
Search Amazon Linux 2023
    |
    v
Select the correct architecture and region
```

The original demonstration used:

```text
ami-00edab338ef6a6c20
```

**Do not blindly reuse this AMI ID in another region or account.**

Verify that it still exists and is suitable for the target region and architecture.

---

## Error 3 — ec2:CreateSecurityGroup denied by SCP

### Error

```text
ec2:CreateSecurityGroup

with an explicit deny in a service control policy
```

### Cause

Terraform was configured to use the wrong AWS region.

The account's organization-level restrictions prevented the operation in that region.

### Fix

We changed the provider configuration.

```hcl
provider "aws" {
  region = "ap-southeast-2"
}
```

### Lesson

Always verify the region before creating infrastructure.

An AWS account may have organization-level restrictions on:

- Regions.
- Instance types.
- Resource creation.
- API operations.
- Public networking.

A working configuration in one AWS account may not work in another.

---

## Error 4 — t3.medium not eligible for Free Tier

### Error

```text
InvalidParameterCombination:

The specified instance type is not eligible
for Free Tier.
```

### Cause

The selected instance type was not eligible under the account's Free Tier rules.

Eligibility depends on the account, its creation date, and the current AWS program terms.

Do not assume an instance is free simply because it was free under an older Free Tier offering.

### Check eligible instance types

PowerShell:

```powershell
aws ec2 describe-instance-types `
  --filters Name=free-tier-eligible,Values=true `
  --region ap-southeast-2 `
  --query "InstanceTypes[*].[InstanceType]" `
  --output text | sort
```

The original session returned options including:

```text
c7i-flex.large
m7i-flex.large
t3.micro
t3.small
t4g.micro
t4g.small
t8i.micro
t8i.small
t9g.micro
t9g.small
```

This list is an observation from that session, not a permanent guarantee of eligibility.

### Instance type comparison

| Instance type | Architecture | Memory | Consideration |
|---|---|---:|---|
| t3.micro | x86 | 1 GiB | May be too small for the full demonstration |
| t3.small | x86 | 2 GiB | Used in the original deployment |
| t4g.micro | ARM | 1 GiB | Requires a compatible ARM image |
| t4g.small | ARM | 2 GiB | Requires a compatible ARM image |

### Why did we select t3.small?

It provides more memory than t3.micro and uses x86 architecture, matching the selected AMI.

### Fix

Change the environment configuration:

```hcl
module "compute" {
  source = "../../modules/compute"

  cluster_name     = "cloudforge"
  instance_type    = "t3.small"
  key_name         = "my-aws-key"
  allowed_ssh_cidr = "YOUR_PUBLIC_IP/32"
}
```

---

## Error 5 — Changing the module default did not change the instance type

### Cause

The module had:

```hcl
variable "instance_type" {
  type    = string
  default = "t3.small"
}
```

But the environment explicitly passed another value.

```hcl
instance_type = "t3.medium"
```

The explicit caller argument overrides the default.

### Fix

Change the value in:

```text
infra/terraform/envs/aws-demo/main.tf
```

### Lesson

Terraform modules separate reusable infrastructure logic from environment-specific configuration.

This makes modules reusable across environments.

---

## Error 6 — SSH key file was written as UTF-16

### Error

```text
Load key "my-aws-key.pem": invalid format
```

### Cause

We captured AWS CLI output using:

```powershell
aws ec2 create-key-pair ... > my-aws-key.pem
```

In Windows PowerShell 5.1, the `>` redirection operator can write text files using UTF-16 LE encoding.

SSH expects a valid PEM file, not a UTF-16 encoded text file.

### Diagnose the file

```powershell
Format-Hex -Path $KEY | Select-Object -First 1
```

A UTF-16 file may begin with:

```text
FF FE
```

A valid PEM text file begins with readable ASCII characters, such as:

```text
-----BEGIN
```

### Better way to save the key

```powershell
$KEY_PATH = "C:\projects\CloudForge\my-aws-key.pem"

aws ec2 create-key-pair `
  --key-name my-aws-key `
  --region ap-southeast-2 `
  --query 'KeyMaterial' `
  --output text |
  Out-File -FilePath $KEY_PATH -Encoding ascii -NoNewline
```

### Lesson

When saving command output that another application must parse, pay attention to encoding.

Examples include:

- SSH private keys.
- YAML files.
- JSON configuration.
- Certificates.
- Scripts.

Do not blindly use PowerShell's `>` redirection for sensitive structured files.

---

## Error 7 — SSH private key permissions were too open

### Error

```text
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
@         WARNING: UNPROTECTED PRIVATE KEY FILE!          @
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@

Permissions for 'my-aws-key.pem' are too open.
This private key will be ignored.
```

### Cause

The key inherited permissions from the parent project directory.

Other Windows users or groups could potentially read the private key.

OpenSSH refuses to use private keys with overly broad permissions.

### Fix

PowerShell:

```powershell
$KEY = "C:\projects\CloudForge\my-aws-key.pem"

icacls $KEY /inheritance:r

icacls $KEY /remove:g "BUILTIN\Users" "Authenticated Users" "Everyone"

icacls $KEY /grant:r "${env:USERNAME}:(R)"
```

### Verify

```powershell
icacls $KEY
```

The intended result is that only the current user and necessary system identities can access the key.

The exact output may differ depending on whether the machine is domain-joined.

### Lesson

Private SSH keys must be protected.

A private key should not be readable by unrelated users.

---

## Error 8 — Read-only permissions prevented rewriting the key

### Error

```text
Access to the path 'my-aws-key.pem' is denied.
```

### Cause

We had already restricted the key's permissions to read-only.

Then we tried to rewrite the file.

### Fix

Temporarily grant full control:

```powershell
icacls $KEY /reset

icacls $KEY /grant:r "${env:USERNAME}:(F)"
```

Perform the required file operation.

Then restrict access again:

```powershell
icacls $KEY /inheritance:r

icacls $KEY /grant:r "${env:USERNAME}:(R)"
```

### Permission meanings

| Permission | Meaning |
|---|---|
| R | Read |
| W | Write |
| M | Modify |
| F | Full control |

### Lesson

Do not lock a file before finishing all operations that need to modify it.

Grant the necessary permissions, finish writing, and then restrict access.

---

## Error 9 — PEM file had incorrect line breaks

### Symptom

The file contained the PEM header and footer, but the Base64 body was on one long line.

A PEM file should have the correct header, body, and footer structure.

### Diagnose

```powershell
(Get-Content $KEY).Count
```

The original file had one line, which indicated a formatting problem.

### Fix

The following procedure extracts the PEM body, removes whitespace, and wraps the Base64 data into 64-character lines.

```powershell
$KEY_PATH = "C:\projects\CloudForge\my-aws-key.pem"

icacls $KEY_PATH /grant:r "${env:USERNAME}:(F)"

$raw = [System.IO.File]::ReadAllText($KEY_PATH)

if ($raw -match '-----BEGIN RSA PRIVATE KEY-----([\s\S]*?)-----END RSA PRIVATE KEY-----') {

    $body = ($Matches[1] -replace '\s', '')

    $lines = @()

    for ($i = 0; $i -lt $body.Length; $i += 64) {
        $length = [Math]::Min(64, $body.Length - $i)
        $lines += $body.Substring($i, $length)
    }

    $pem = "-----BEGIN RSA PRIVATE KEY-----`n" +
           ($lines -join "`n") +
           "`n-----END RSA PRIVATE KEY-----`n"

    [System.IO.File]::WriteAllBytes(
        $KEY_PATH,
        [System.Text.Encoding]::ASCII.GetBytes($pem)
    )
}

icacls $KEY_PATH /inheritance:r

icacls $KEY_PATH /grant:r "${env:USERNAME}:(R)"
```

### Verify

```powershell
(Get-Content $KEY_PATH).Count
```

The file should contain multiple lines rather than one long line.

**Important:** This repair procedure assumes the original file contains the correct RSA PEM header and footer. Do not use it to convert an unrelated or corrupted key. If the original private key material is lost, generate a new EC2 key pair and update the corresponding Terraform configuration.

---

## Error 10 — Security group already existed

### Error

```text
InvalidGroup.Duplicate:

The security group 'cloudforge-k3s-sg'
already exists for VPC ...
```

### Cause

A previous Terraform apply created the security group but failed before completing the rest of the infrastructure.

The security group remained in AWS.

A later apply attempted to create the same named security group again.

### Fix

First, identify the existing security group.

```powershell
$sg = aws ec2 describe-security-groups `
  --filters "Name=group-name,Values=cloudforge-k3s-sg" `
  --region ap-southeast-2 `
  --query "SecurityGroups[0].GroupId" `
  --output text

$sg
```

Only delete it after confirming that it belongs to this demonstration and is not being used by another resource.

```powershell
if ($sg -and $sg -ne "None") {
    aws ec2 delete-security-group `
      --group-id $sg `
      --region ap-southeast-2
}
```

If deletion fails with `DependencyViolation`, an instance or another resource may still be using the security group.

Terminate or detach the dependent resources first.

### Lesson

A failed Terraform apply does not guarantee that AWS rolled back every resource.

Always inspect AWS after a partially failed deployment.

---

## Error 11 — terraform destroy reported zero resources destroyed

### Symptom

Terraform reported:

```text
Destroy complete! Resources: 0 destroyed.
```

But EC2 instances were still running.

### Cause

Terraform's state file had been deleted or was no longer tracking the resources.

Terraform could not destroy resources it did not know about.

Remember:

```text
terraform.tfstate deleted
        |
        v
Terraform loses its resource tracking
        |
        v
AWS resources may still exist
        |
        v
Billing may continue
```

### Fix: inspect EC2 directly

```powershell
$ids = aws ec2 describe-instances `
  --filters `
    "Name=tag:Cluster,Values=cloudforge" `
    "Name=instance-state-name,Values=running,pending,stopping" `
  --region ap-southeast-2 `
  --query "Reservations[].Instances[].InstanceId" `
  --output text
```

If instances are returned, terminate only the confirmed CloudForge instances.

```powershell
if ($ids -and $ids -ne "None") {
    aws ec2 terminate-instances `
      --instance-ids $ids `
      --region ap-southeast-2
}
```

Wait and verify their state.

```powershell
Start-Sleep -Seconds 90
```

Then inspect again:

```powershell
aws ec2 describe-instances `
  --filters `
    "Name=tag:Cluster,Values=cloudforge" `
    "Name=instance-state-name,Values=running,pending,stopping" `
  --region ap-southeast-2 `
  --query "Reservations[].Instances[].InstanceId" `
  --output text
```

Delete the security group only after confirming it is no longer in use.

```powershell
$sg = aws ec2 describe-security-groups `
  --filters "Name=group-name,Values=cloudforge-k3s-sg" `
  --region ap-southeast-2 `
  --query "SecurityGroups[0].GroupId" `
  --output text

if ($sg -and $sg -ne "None") {
    aws ec2 delete-security-group `
      --group-id $sg `
      --region ap-southeast-2
}
```

Delete the AWS key pair if it was created specifically for this demo and is no longer needed.

```powershell
aws ec2 delete-key-pair `
  --key-name my-aws-key `
  --region ap-southeast-2
```

### Lesson

Terraform state is important.

Do not delete it while Terraform-managed resources still exist.

If state is lost, recover or import the resources where possible rather than assuming that `terraform destroy` will find them automatically.

---

# 8. Complete Deployment Workflow

This section puts the commands in the order used for the deployment.

Run the commands from the correct project directories.

## 8.1 Open the project

PowerShell:

```powershell
cd C:\projects\CloudForge

cd infra\terraform\envs\aws-demo
```

## 8.2 Verify AWS credentials

```powershell
aws sts get-caller-identity
```

This checks which AWS identity the CLI is currently using.

If this command fails, resolve the AWS credentials or authentication problem before continuing.

## 8.3 Verify the region

```powershell
aws configure get region
```

The target region for this deployment is:

```text
ap-southeast-2
```

You can also pass `--region ap-southeast-2` to individual AWS CLI commands.

## 8.4 Verify the key pair

```powershell
aws ec2 describe-key-pairs `
  --key-names my-aws-key `
  --region ap-southeast-2
```

The key pair must already exist in the selected region.

The local private key file must also exist.

```powershell
Test-Path "C:\projects\CloudForge\my-aws-key.pem"
```

Expected:

```text
True
```

## 8.5 Initialize Terraform

```powershell
terraform init
```

Terraform downloads the required provider and initializes the working directory.

Expected result:

```text
Terraform has been successfully initialized!
```

## 8.6 Format the files

```powershell
terraform fmt -recursive
```

This formats Terraform configuration files.

## 8.7 Validate the configuration

```powershell
terraform validate
```

Expected:

```text
Success! The configuration is valid.
```

Validation checks Terraform configuration structure and consistency.

It does not prove that AWS permissions, quotas, AMIs, or instance eligibility will allow deployment.

## 8.8 Preview the changes

```powershell
terraform plan
```

Review the plan carefully.

You should expect Terraform to create:

- One security group.
- One k3s server instance.
- Two k3s agent instances.

Before applying, check that:

- The AWS region is correct.
- The AMI is valid for the region.
- The instance type is eligible.
- The key pair exists.
- The SSH CIDR is appropriately restricted.
- The k3s token is not a weak production secret.

## 8.9 Apply the configuration

```powershell
terraform apply
```

Terraform displays the proposed changes and asks for confirmation.

Enter:

```text
yes
```

Terraform then creates the AWS resources.

## 8.10 Inspect the outputs

```powershell
terraform output
```

You should see:

```text
server_public_ip
agent_public_ips
kubeconfig_hint
```

Save the server's public IP.

For the remaining commands:

```powershell
$SERVER_IP = "PASTE_SERVER_PUBLIC_IP"
```

Replace the placeholder with the actual Terraform output.

---

# 9. Verify the Kubernetes Cluster

An EC2 instance being created does not mean Kubernetes is ready.

We need to verify the Kubernetes API and the nodes.

## 9.1 Wait for the Kubernetes API

PowerShell:

```powershell
$SERVER_IP = "PASTE_SERVER_PUBLIC_IP"

do {
    Start-Sleep -Seconds 10

    $code = curl.exe -sk `
      -o NUL `
      -w "%{http_code}" `
      "https://${SERVER_IP}:6443/version" 2>$null

    Write-Host "HTTP status: $code"

} while ($code -ne "401" -and $code -ne "200")

Write-Host "Kubernetes API is reachable"
```

### What do the HTTP responses mean?

| Response | Meaning |
|---|---|
| 000 | Connection could not be established |
| 503 | Service may not be ready |
| 401 | API is reachable but the request is unauthenticated |
| 200 | Request succeeded |

For this unauthenticated endpoint check, HTTP 401 can be a successful sign that the Kubernetes API is responding.

It does not prove that the entire cluster is healthy.

## 9.2 Test SSH connectivity

```powershell
$KEY = "C:\projects\CloudForge\my-aws-key.pem"

ssh -i $KEY ec2-user@$SERVER_IP "hostname"
```

Expected output resembles:

```text
ip-172-31-xx-xx.ap-southeast-2.compute.internal
```

This proves that SSH connectivity works and the server is accessible.

## 9.3 Verify the server's cloud-init status

SSH into the server:

```powershell
ssh -i $KEY ec2-user@$SERVER_IP
```

Inspect cloud-init:

```bash
sudo cloud-init status --long
```

Inspect the cloud-init log:

```bash
sudo tail -n 100 /var/log/cloud-init-output.log
```

Inspect k3s:

```bash
sudo systemctl status k3s
```

Exit SSH:

```bash
exit
```

These checks are useful if the server exists but the Kubernetes API never becomes ready.

---

# 10. Connect kubectl from Windows

Now we want to manage the remote AWS Kubernetes cluster from our Windows laptop.

We need the server's kubeconfig.

## 10.1 What is kubeconfig?

A kubeconfig file tells kubectl:

- Which Kubernetes cluster to connect to.
- Which API server endpoint to use.
- Which credentials to present.
- Which user or context to select.

The default k3s kubeconfig is:

```text
/etc/rancher/k3s/k3s.yaml
```

Our cloud-init script copies it to:

```text
/home/ec2-user/k3s.yaml
```

## 10.2 Create the local kube directory

PowerShell:

```powershell
New-Item -ItemType Directory -Force -Path "$HOME\.kube" | Out-Null
```

## 10.3 Retrieve the kubeconfig

```powershell
$KEY = "C:\projects\CloudForge\my-aws-key.pem"
$SERVER_IP = "PASTE_SERVER_PUBLIC_IP"

ssh -i $KEY ec2-user@$SERVER_IP "cat /home/ec2-user/k3s.yaml" `
  | ForEach-Object {
      $_ -replace "127.0.0.1", $SERVER_IP
  } `
  | Set-Content -Path "$HOME\.kube\config-aws" -Encoding utf8
```

### What are we changing?

The original kubeconfig uses:

```yaml
server: https://127.0.0.1:6443
```

That address points to the server itself.

Our laptop is not the server.

We replace the loopback address with the server's public IP:

```yaml
server: https://SERVER_PUBLIC_IP:6443
```

This allows kubectl on our laptop to connect to the remote Kubernetes API.

**PowerShell note:** Windows PowerShell 5.1 and PowerShell 7 differ in UTF-8 encoding behavior. If your kubectl version reports a YAML parsing issue, inspect the file for a UTF-8 BOM and rewrite it using UTF-8 without BOM.

## 10.4 Set KUBECONFIG

```powershell
$env:KUBECONFIG = "$HOME\.kube\config-aws"
```

This tells kubectl to use the AWS cluster configuration.

## 10.5 Verify the cluster

```powershell
kubectl cluster-info
```

Then:

```powershell
kubectl get nodes
```

Expected output resembles:

```text
NAME         STATUS   ROLES                  AGE   VERSION
k3s-server   Ready    control-plane,master   3m    v1.31.x
k3s-agent-1  Ready    <none>                 1m    v1.31.x
k3s-agent-2  Ready    <none>                 1m    v1.31.x
```

The exact Kubernetes version and node ages may differ.

## 10.6 What does Ready mean?

A node with `Ready` status has reported that it is healthy enough to accept workloads according to Kubernetes node conditions.

Our target is:

```text
3 nodes
3 Ready
```

This is the main D5 verification milestone.

## 10.7 Inspect the cluster further

```powershell
kubectl get nodes -o wide
```

Shows additional node information, including IP addresses and operating system details.

```powershell
kubectl get pods -A
```

Shows pods across all namespaces.

```powershell
kubectl get namespaces
```

Shows the cluster namespaces.

```powershell
kubectl get services -A
```

Shows services across the cluster.

---

# 11. Destroy AWS Resources

This is one of the most important parts of the exercise.

AWS resources can continue generating charges while they exist.

Do not leave demonstration infrastructure running unintentionally.

## 11.1 Preferred cleanup: Terraform destroy

First, make sure you are in the Terraform environment directory:

```powershell
cd C:\projects\CloudForge\infra\terraform\envs\aws-demo
```

Inspect the state:

```powershell
terraform state list
```

Then destroy:

```powershell
terraform destroy
```

Review the proposed destruction and confirm:

```text
yes
```

Terraform should remove the resources it manages.

## 11.2 Verify EC2 instances are gone

Do not assume cleanup succeeded just because Terraform printed a completion message.

Run:

```powershell
aws ec2 describe-instances `
  --filters `
    "Name=tag:Cluster,Values=cloudforge" `
    "Name=instance-state-name,Values=running,pending,stopping" `
  --region ap-southeast-2 `
  --query "Reservations[].Instances[].InstanceId" `
  --output text
```

If no instance IDs are returned, there are no matching instances in those states.

For a more complete check, inspect terminated and other transitional states too.

## 11.3 Verify the security group

```powershell
aws ec2 describe-security-groups `
  --filters "Name=group-name,Values=cloudforge-k3s-sg" `
  --region ap-southeast-2 `
  --query "SecurityGroups[*].GroupId" `
  --output text
```

If the security group is still present, investigate whether it is still needed or attached to another resource.

## 11.4 Verify the key pair

```powershell
aws ec2 describe-key-pairs `
  --key-names my-aws-key `
  --region ap-southeast-2
```

The AWS key pair is a separate resource from the local `.pem` file.

If it was created only for this demo and is no longer needed, delete the AWS key pair:

```powershell
aws ec2 delete-key-pair `
  --key-name my-aws-key `
  --region ap-southeast-2
```

Deleting the AWS key pair does not automatically delete your local private key file.

## 11.5 Clean the local kubeconfig

After the AWS cluster is no longer needed:

```powershell
Remove-Item "$HOME\.kube\config-aws" -ErrorAction SilentlyContinue

Remove-Item Env:\KUBECONFIG -ErrorAction SilentlyContinue
```

Keep the Terraform state file until Terraform has successfully destroyed the infrastructure and you have verified cleanup.

Do not delete state prematurely.

## 11.6 If Terraform state was lost

If Terraform reports zero resources destroyed but EC2 instances remain, use the AWS CLI recovery process documented in Error 11.

Be careful:

- Filter by the CloudForge cluster tag.
- Confirm the account and region.
- Confirm the resources belong to this demonstration.
- Do not terminate unrelated EC2 instances.

The AWS CLI recovery process is a fallback, not a replacement for normal Terraform state management.

---

# 12. Important Lessons

## 12.1 Real AWS environments have account restrictions

We learned that not every AWS API operation is necessarily available.

Our account encountered SCP restrictions involving:

```text
ec2:DescribeImages
ssm:GetParameter
ec2:CreateSecurityGroup
```

The actual restrictions depended on the account and region.

### What this taught us

In real organizations, cloud teams use policies to enforce:

- Approved regions.
- Approved instance types.
- Approved images.
- Network security rules.
- Resource creation restrictions.

Infrastructure engineers must understand those constraints rather than assuming every AWS operation is available.

## 12.2 Free Tier eligibility must be verified

Do not assume an instance type is free because it was eligible in an older AWS program.

Eligibility can depend on:

- Account creation date.
- Current AWS program rules.
- Instance type.
- Region.
- Usage limits.
- Other account-specific conditions.

Check the current AWS pricing and billing information before provisioning.

## 12.3 Terraform state is critical

The state file connects Terraform's configuration to real AWS resources.

Without state, Terraform may not know what it previously created.

Remember:

```text
Terraform configuration
        +
Terraform state
        |
        v
Terraform manages AWS resources
```

Protect state files.

For team environments, use a remote backend with appropriate security and locking.

## 12.4 Cloud-init removes repetitive manual work

Without cloud-init, we would have to SSH into three machines and manually install software.

With cloud-init:

```text
EC2 starts
    |
    v
cloud-init runs
    |
    v
k3s installs
    |
    v
server becomes ready
    |
    v
agents join
```

This makes infrastructure provisioning repeatable.

## 12.5 Windows file encoding matters

The SSH key problems taught us that Windows file handling can affect Linux tools.

The important lessons were:

- Avoid assuming PowerShell redirection preserves the expected encoding.
- Inspect file contents when SSH reports an invalid key.
- Protect private key permissions.
- Do not attempt to modify a read-only file.
- Preserve the PEM header, Base64 body, and footer.

## 12.6 Resource creation is not application readiness

Terraform can report that an EC2 instance was created before cloud-init has finished installing k3s.

This distinction is important:

```text
EC2 instance created
        |
        v
Operating system booted
        |
        v
cloud-init running
        |
        v
k3s installed
        |
        v
Kubernetes API ready
        |
        v
Agent nodes joined
        |
        v
Cluster ready
```

A successful Terraform apply does not automatically prove that the Kubernetes cluster is healthy.

We must verify the application-level result.

## 12.7 Security is part of infrastructure engineering

Our demonstration used broad network rules to simplify initial connectivity.

For real deployments, we should:

- Restrict public SSH access.
- Restrict Kubernetes API access.
- Use unique secrets.
- Protect kubeconfig files.
- Avoid exposing unnecessary ports.
- Prefer private networking.
- Monitor AWS costs and resource usage.

Infrastructure that works but is unnecessarily exposed is not a good production design.

---

# 13. Interview Preparation

These answers summarize the engineering decisions and problems encountered during D5.

## Q1. How would you provision a Kubernetes cluster on AWS?

**Answer:**

"I used Terraform to provision a security group and three EC2 instances. One instance runs the k3s server, while the other two run as agents.

I used cloud-init to automate the bootstrap process. The server installs k3s in server mode, configures its API certificate with the public IP as a TLS SAN, and installs Helm.

The agent instances wait for the server's Kubernetes API to become reachable before joining with the shared k3s token.

Terraform manages the infrastructure lifecycle, while cloud-init configures the machines. After deployment, I verify the cluster using kubectl and confirm that all three nodes become Ready."

## Q2. Why did you use k3s instead of EKS?

**Answer:**

"I used k3s because it is lightweight and allowed me to demonstrate Kubernetes on real EC2 infrastructure without provisioning a managed Kubernetes control plane.

It helped me understand the underlying infrastructure requirements: server and agent roles, networking, API connectivity, cluster authentication, and bootstrap automation.

EKS would be a natural next step because it provides a managed Kubernetes control plane. The application deployment layer can remain largely the same, while the infrastructure provisioning and cluster integration change."

## Q3. What is the difference between Terraform and cloud-init?

**Answer:**

"Terraform provisions infrastructure resources such as EC2 instances and security groups. Cloud-init configures the operating system after an instance boots.

In my project, Terraform creates the three EC2 instances and passes the cloud-init scripts through user data. Cloud-init then installs k3s, installs Helm on the server, and connects the agents to the cluster."

## Q4. What is Terraform state?

**Answer:**

"Terraform state is the record of the infrastructure Terraform manages. It stores resource information and IDs so Terraform can compare the desired configuration with the actual infrastructure.

I learned why state management matters when a destroy operation reported zero resources destroyed after the state file had been lost. The EC2 instances were still running because Terraform no longer tracked them.

That experience taught me to protect state files, use remote state for team environments, and verify AWS resources independently after cleanup."

## Q5. What went wrong during deployment?

**Answer:**

"The main problems were AWS account governance restrictions and Windows-specific file handling.

Our AWS account had Service Control Policies that blocked some API operations, including AMI discovery through DescribeImages. I had to use a known AMI ID and the permitted region.

I also encountered instance-type eligibility restrictions, so I checked which instance types were available to the account.

On Windows, the SSH private key was initially written with an incompatible encoding and inherited permissions that were too broad. I corrected the file encoding and restricted its permissions.

The experience taught me to verify account constraints, understand Terraform state, and inspect the actual infrastructure instead of assuming that a successful command means everything worked."

## Q6. What is an AWS SCP?

**Answer:**

"An SCP, or Service Control Policy, is an AWS Organizations policy that defines the maximum permissions available to accounts or organizational units.

It can restrict actions even when an IAM identity policy allows them.

In my deployment, SCP restrictions affected AMI discovery and region-specific resource creation."

## Q7. Why did the agents use the server's private IP?

**Answer:**

"The server and agents were deployed within the same AWS network. They can communicate using private IP addresses without routing their internal cluster traffic through public IP addresses.

The agents use the server's private IP to reach the Kubernetes API on port 6443."

## Q8. Why did you use cloud-init?

**Answer:**

"Cloud-init automates instance initialization. It allowed me to install and configure k3s automatically when the EC2 instances booted.

Without it, I would have needed to SSH into each instance and repeat the setup manually.

It made the cluster provisioning process more repeatable."

## Q9. How do you verify that the deployment succeeded?

**Answer:**

"I verify the Kubernetes API endpoint, test SSH connectivity, retrieve the kubeconfig, and run kubectl get nodes.

The final verification is that the server and both agent nodes appear in the cluster with Ready status.

This proves more than just successful EC2 instance creation."

## Q10. What would you improve for production?

**Answer:**

"I would improve the security and operational design.

I would restrict SSH and Kubernetes API access, use a generated secret for the k3s token, protect kubeconfig files, and use remote Terraform state with locking.

I would also improve AMI discovery through an approved mechanism, use a more robust cloud-init readiness check with timeouts, and consider a highly available control plane or managed Kubernetes through EKS."

---

# 14. Git Commit and Repository Hygiene

The final deliverables should be committed to the CloudForge repository.

## 14.1 Files to commit

```text
infra/terraform/modules/compute/
    main.tf
    variables.tf
    outputs.tf
    cloud-init-server.sh
    cloud-init-agent.sh

infra/terraform/envs/aws-demo/
    providers.tf
    main.tf
    outputs.tf

docs/
    aws-verification.md
```

## 14.2 Update .gitignore

Add:

```gitignore
# Terraform working directory
.terraform/

# Terraform state
*.tfstate
*.tfstate.*

# Terraform crash logs
crash.log
crash.*.log

# Terraform variable files containing secrets
*.tfvars
*.tfvars.json

# SSH private keys
*.pem

# Local kubeconfig files
config-aws
kubeconfig
```

**Important:** Do not ignore every `.tfvars` file automatically if the repository needs to track safe example configuration. A better pattern is to commit a sanitized `terraform.tfvars.example` and ignore actual secret-bearing variable files.

Never commit:

- Private SSH keys.
- Terraform state containing secrets.
- Production k3s tokens.
- Kubeconfig credentials.
- AWS access keys.

## 14.3 Verify Git status

From the repository root:

```powershell
cd C:\projects\CloudForge

git status
```

Review the files carefully.

Make sure no private key or Terraform state file is staged.

## 14.4 Stage the D5 files

```powershell
git add infra/ .gitignore docs/aws-verification.md
```

Inspect what will be committed:

```powershell
git status
```

Review the actual staged changes:

```powershell
git diff --cached
```

## 14.5 Commit

```powershell
git commit -m "feat(d5): provision three-node k3s cluster on AWS

- Add reusable Terraform compute module
- Provision one k3s server and two agent instances
- Add security group and EC2 configuration
- Bootstrap k3s using cloud-init
- Configure agent joining through the private API endpoint
- Document AWS SCP restrictions and deployment verification
"
```

## 14.6 Push

```powershell
git push origin main
```

---

# 15. D6 — What's Next?

D5 demonstrates that CloudForge can provision and run Kubernetes infrastructure on real AWS EC2 instances.

D6 focuses on completing the project and presenting it professionally.

## 15.1 Planned D6 tasks

| Task | Purpose |
|---|---|
| Demo video | Demonstrate the platform end to end |
| README polish | Explain architecture and setup |
| Architecture diagram | Communicate system design |
| ADR documentation | Explain important engineering decisions |
| Final testing | Verify the complete workflow |
| Git tag | Publish a stable release |
| Repository cleanup | Remove temporary files and secrets |

## 15.2 Demo video

The video should demonstrate:

1. CloudForge architecture.
2. Kubernetes environment.
3. Application deployment.
4. Prometheus metrics.
5. SLO-based deployment gate.
6. Terraform provisioning on AWS.
7. Three-node k3s cluster verification.
8. Cleanup.

## 15.3 README improvements

The README should include:

- Project overview.
- Architecture diagram.
- Technology stack.
- Features.
- Local development instructions.
- Kubernetes deployment instructions.
- AWS provisioning instructions.
- Security considerations.
- Screenshots or demo video.
- Lessons learned.

## 15.4 EKS as an optional extension

EKS is a possible future extension.

A typical EKS infrastructure project would involve:

- EKS control plane.
- Managed node group.
- IAM roles.
- OIDC provider.
- IRSA configuration.
- VPC and subnet configuration.
- Cluster access configuration.

The existing Helm and GitOps deployment layer can remain conceptually similar, although cluster-specific configuration and integration will need to be handled.

The important distinction:

```text
D5:
Terraform + EC2 + k3s

Future EKS:
Terraform + EKS + managed node groups
```

EKS is not required to demonstrate the D5 milestone.

---

# 16. Final D5 Summary

D5 extends CloudForge from local Kubernetes to real AWS infrastructure.

We used Terraform to provision a security group and three EC2 instances in the Sydney region. One instance runs the k3s server, while the other two run as agents.

We used cloud-init to automate the installation and configuration of k3s. The server starts the Kubernetes control plane, configures the API certificate with its public IP, and installs Helm. The agents wait for the server's API endpoint to become reachable before joining the cluster with the shared token.

After provisioning, we retrieved the kubeconfig, configured kubectl on Windows, and verified the cluster by checking that all three nodes became Ready.

The deployment also exposed several practical infrastructure challenges: AWS Service Control Policy restrictions, AMI discovery limitations, instance-type eligibility, SSH key encoding, Windows file permissions, duplicate security groups, and Terraform state recovery.

These problems taught us that infrastructure engineering involves more than writing valid Terraform code. We must understand cloud account policies, operating-system behavior, networking, resource lifecycle management, security, and verification.

The central D5 achievement is:

**CloudForge can provision a real three-node Kubernetes cluster on AWS using Infrastructure as Code and automated machine bootstrapping.**

The portability story is:

```text
             CloudForge
                 |
        +--------+--------+
        |                 |
        v                 v
   Local kind        AWS EC2
                         |
                         v
                        k3s
                         |
                         v
                  3-node cluster
```

The platform is no longer demonstrated only on a local machine.

We have taken the next step toward running it on real cloud infrastructure.

---

# D5 Completion Checklist

Use this checklist to confirm the milestone.

- [ ] Terraform provider configured for ap-southeast-2.
- [ ] AWS credentials verified.
- [ ] EC2 key pair available.
- [ ] Terraform module created.
- [ ] Security group configured.
- [ ] One k3s server instance provisioned.
- [ ] Two k3s agent instances provisioned.
- [ ] Server cloud-init completed.
- [ ] Agent cloud-init completed.
- [ ] Kubernetes API reachable.
- [ ] SSH connection verified.
- [ ] Kubeconfig retrieved.
- [ ] kubectl configured on Windows.
- [ ] Three nodes visible in Kubernetes.
- [ ] All three nodes show Ready.
- [ ] Terraform cleanup tested.
- [ ] AWS resources independently verified as removed.
- [ ] No `.pem` files committed.
- [ ] No Terraform state files committed.
- [ ] No production secrets committed.
- [ ] D5 documentation committed to Git.

**D5 is complete when the three-node AWS k3s cluster has been verified and the AWS resources have been safely cleaned up.**