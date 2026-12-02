# modules/compute/main.tf
# The data "aws_ami" block has been completely removed.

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
    description = "Inter-node (self)"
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
  ami                    = "ami-00edab338ef6a6c20" # Hardcoded AL2023 x86_64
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
  ami                    = "ami-00edab338ef6a6c20" # Same hardcoded AMI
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
