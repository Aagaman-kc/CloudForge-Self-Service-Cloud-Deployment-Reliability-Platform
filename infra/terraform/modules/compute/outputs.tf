output "server_public_ip" {
  description = "Public IP of the k3s control-plane server"
  value       = aws_instance.k3s_server.public_ip
}

output "server_private_ip" {
  description = "Private IP of the k3s server (for agent join)"
  value       = aws_instance.k3s_server.private_ip
}

output "agent_public_ips" {
  description = "Public IPs of the k3s agent nodes"
  value       = aws_instance.k3s_agent[*].public_ip
}

output "security_group_id" {
  description = "ID of the cluster security group"
  value       = aws_security_group.k3s.id
}