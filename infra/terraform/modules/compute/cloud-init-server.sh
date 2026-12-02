#!/bin/bash
set -eux

# Install k3s server
# --tls-san: include public IP in API cert so kubectl from laptop works
# --token: shared secret agents will use
curl -sfL https://get.k3s.io | INSTALL_K3S_EXEC="server \
  --write-kubeconfig-mode 644 \
  --token ${k3s_token} \
  --tls-san $(curl -s http://169.254.169.254/latest/meta-data/public-ipv4) \
  --node-name k3s-server" sh -

# Wait for k3s to be ready
echo "Waiting for k3s to be ready..."
until kubectl get nodes 2>/dev/null | grep -q "Ready"; do
  sleep 5
done
echo "k3s server is ready"

# Install Helm
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | bash

# Save kubeconfig at a predictable path for later retrieval
cp /etc/rancher/k3s/k3s.yaml /home/ec2-user/k3s.yaml
chown ec2-user:ec2-user /home/ec2-user/k3s.yaml