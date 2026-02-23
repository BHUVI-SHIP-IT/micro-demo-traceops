#!/bin/bash
set -e

# 1. Check Docker
echo "Checking Docker..."
if ! docker info > /dev/null 2>&1; then
  echo "Docker is not running or current user cannot access it."
  exit 1
fi
echo "Docker is running."

# 2. Create Kind Cluster
if ! kind get clusters | grep -q "online-boutique"; then
  echo "Creating Kind cluster 'online-boutique'..."
  kind create cluster --name online-boutique
else
  echo "Cluster 'online-boutique' already exists."
fi

# 3. Deploy Base Application
echo "Applying base Kubernetes manifests..."
kubectl apply -f release/kubernetes-manifests.yaml

# 4. Deploy OTel Infrastructure (Jaeger + OTel Collector)
echo "Applying OTel infrastructure (Jaeger + Collector)..."
kubectl apply -f otel-local-manifests.yaml

# 5. Patch services to enable OTel tracing via env vars
echo "Patching services with ENABLE_TRACING and COLLECTOR_SERVICE_ADDR..."

OTEL_SERVICES=(checkoutservice currencyservice emailservice frontend paymentservice productcatalogservice recommendationservice)

for svc in "${OTEL_SERVICES[@]}"; do
  echo "  Patching $svc..."
  kubectl set env deployment/$svc \
    ENABLE_TRACING=1 \
    COLLECTOR_SERVICE_ADDR=opentelemetrycollector:4317 \
    OTEL_SERVICE_NAME=$svc
done

# 6. Wait for Pods to be Ready
echo "Waiting for deployments to be ready (timeout: 300s)..."
ALL_SERVICES=(
  frontend
  adservice
  cartservice
  checkoutservice
  currencyservice
  emailservice
  loadgenerator
  paymentservice
  productcatalogservice
  recommendationservice
  redis-cart
  shippingservice
  jaeger
  opentelemetrycollector
)

for svc in "${ALL_SERVICES[@]}"; do
  echo "  Waiting for $svc..."
  kubectl wait --for=condition=available --timeout=300s deployment/$svc || echo "  Warning: $svc did not become ready in time."
done

# 7. Setup Port Forwarding
echo "Setting up port-forwarding..."
pkill -f "kubectl port-forward" || true
sleep 1

echo "  Frontend -> http://localhost:8080"
kubectl port-forward svc/frontend-external 8080:80 > /dev/null 2>&1 &

echo "  Jaeger UI -> http://localhost:16686"
kubectl port-forward svc/jaeger 16686:16686 > /dev/null 2>&1 &

echo ""
echo "================================================"
echo "  Deployment Complete!"
echo "  Online Boutique:  http://localhost:8080"
echo "  Jaeger UI:        http://localhost:16686"
echo "================================================"
echo ""
echo "OTel-instrumented services:"
for svc in "${OTEL_SERVICES[@]}"; do
  echo "  ✓ $svc -> opentelemetrycollector:4317"
done
