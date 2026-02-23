#!/bin/bash
set -e

echo "=== Application Deployment ==="

# 1. Deploy Application
echo "Applying Kubernetes manifests..."
kubectl apply -f release/kubernetes-manifests.yaml

# 2. Wait for Deployments
echo "Waiting for deployments to be ready (timeout: 300s)..."
deployments=(
  "frontend" "adservice" "cartservice" "checkoutservice" 
  "currencyservice" "emailservice" "loadgenerator" "paymentservice" 
  "productcatalogservice" "recommendationservice" "redis-cart" "shippingservice"
)

for dep in "${deployments[@]}"; do
  kubectl wait --for=condition=available --timeout=300s "deployment/$dep"
done

# 3. Setup Port Forwarding
echo "Setting up port-forward to localhost:8080..."
pkill -f "kubectl port-forward svc/frontend-external" || true
kubectl port-forward svc/frontend-external 8080:80 > /dev/null 2>&1 &

echo "------------------------------------------------"
echo "Deployment Complete!"
echo "Access the Online Boutique at: http://localhost:8080"
echo "------------------------------------------------"
