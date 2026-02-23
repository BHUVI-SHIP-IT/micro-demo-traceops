#!/bin/bash
set -e

# 1. Start Docker Service
echo "Starting Docker..."
sudo systemctl start docker

# 2. Check strict prerequisites
# Ensure docker socket is accessible
if ! docker info > /dev/null 2>&1; then
  echo "Docker is not running or current user cannot access it."
  echo "Try running: sudo usermod -aG docker $USER && newgrp docker"
  exit 1
fi

# 3. Create Kind Cluster
# Check if cluster already exists to avoid error
if ! kind get clusters | grep -q "online-boutique"; then
  echo "Creating Kind cluster 'online-boutique'..."
  kind create cluster --name online-boutique
else
  echo "Cluster 'online-boutique' already exists."
fi

# 4. Deploy Application
# Using the release manifest which pulls public images (faster, no local build needed)
echo "Applying Kubernetes manifests..."
kubectl apply -f release/kubernetes-manifests.yaml

# 5. Wait for Pods to be Ready
echo "Waiting for deployments to be ready (timeout: 300s)..."
kubectl wait --for=condition=available --timeout=300s deployment/frontend
kubectl wait --for=condition=available --timeout=300s deployment/adservice
kubectl wait --for=condition=available --timeout=300s deployment/cartservice
kubectl wait --for=condition=available --timeout=300s deployment/checkoutservice
kubectl wait --for=condition=available --timeout=300s deployment/currencyservice
kubectl wait --for=condition=available --timeout=300s deployment/emailservice
kubectl wait --for=condition=available --timeout=300s deployment/loadgenerator
kubectl wait --for=condition=available --timeout=300s deployment/paymentservice
kubectl wait --for=condition=available --timeout=300s deployment/productcatalogservice
kubectl wait --for=condition=available --timeout=300s deployment/recommendationservice
kubectl wait --for=condition=available --timeout=300s deployment/redis-cart
kubectl wait --for=condition=available --timeout=300s deployment/shippingservice

# 6. Setup Port Forwarding
echo "Setting up port-forward to localhost:8080..."
# Kill existing port-forward if any
pkill -f "kubectl port-forward svc/frontend-external" || true
# Start new port-forward in background
kubectl port-forward svc/frontend-external 8080:80 > /dev/null 2>&1 &

echo "------------------------------------------------"
echo "Deployment Complete!"
echo "Access the Online Boutique at: http://localhost:8080"
echo "------------------------------------------------"
