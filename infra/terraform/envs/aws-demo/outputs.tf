output "server_public_ip" {
  description = "SSH: ssh ec2-user@<this-ip>"
  value       = module.compute.server_public_ip
}

output "agent_public_ips" {
  description = "Public IPs of agent nodes"
  value       = module.compute.agent_public_ips
}

output "kubeconfig_hint" {
  description = "How to fetch the kubeconfig"
  value       = "ssh ec2-user@${module.compute.server_public_ip} 'cat /home/ec2-user/k3s.yaml'"
}