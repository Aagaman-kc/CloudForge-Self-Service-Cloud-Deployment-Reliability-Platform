#!/bin/bash
set -eux

# Wait for the server API to accept connections
echo "Waiting for k3s server at ${server_ip}:6443..."
until curl -k -s https://${server_ip}:6443 > /dev/null 2>&1; do
  sleep 5
done
echo "Server is reachable"

# Join the cluster as an agent
curl -sfL https://get.k3s.io | \
  K3S_URL="https://${server_ip}:6443" \
  K3S_TOKEN="${k3s_token}" \
  INSTALL_K3S_EXEC="agent --node-name $(hostname)" sh -

echo "Agent joined the cluster"