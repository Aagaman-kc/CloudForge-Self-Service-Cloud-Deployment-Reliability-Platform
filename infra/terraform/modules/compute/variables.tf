variable "cluster_name" {
  description = "Name prefix for all resources (e.g., cloudforge)"
  type        = string
}

variable "instance_type" {
  description = "EC2 instance type for all 3 nodes"
  type        = string
  default     = "t3.small"
}

variable "key_name" {
  description = "EC2 key pair name for SSH access (empty = no SSH)"
  type        = string
  default     = ""
}

variable "allowed_ssh_cidr" {
  description = "CIDR allowed to SSH into the nodes"
  type        = string
  default     = "0.0.0.0/0"
}

variable "k3s_token" {
  description = "Shared secret for k3s cluster join"
  type        = string
  default     = "cloudforge-k3s-token"
  sensitive   = true
}