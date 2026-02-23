#!/bin/bash
set -e

echo "=== Infrastructure Setup ==="

# 1. Start Docker Service
echo "Starting Docker..."
sudo systemctl start docker

# 2. Check strict prerequisites
if ! docker info > /dev/null 2>&1; then
  echo "Docker is not running or current user cannot access it."
  echo "Try running: sudo usermod -aG docker $USER && newgrp docker"
  exit 1
fi

# 3. Create Kind Cluster
if ! kind get clusters | grep -q "online-boutique"; then
  echo "Creating Kind cluster 'online-boutique'..."
  kind create cluster --name online-boutique
else
  echo "Cluster 'online-boutique' already exists."
fi

echo "Infrastructure ready."
