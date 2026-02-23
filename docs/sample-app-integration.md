# Integrating sample_app into the Observability Stack

This guide walks through deploying the new `sample_app` service and wiring it into the full observability stack (Prometheus → Metrics, Logstash → Logs, Jaeger → Traces).

## Prerequisites

- Kind cluster running with microservices-demo deployed
- Prometheus, Logstash, Jaeger, and Elasticsearch running in the cluster
- Docker CLI available for building images
- `kubectl` configured to your Kind cluster
- `skaffold` installed (optional, for auto-deploy)

## Quick Start (3 Steps)

### 1. Build the Docker Image

```bash
# Option A: Using Docker directly
docker build -t sample-app:latest src/sample_app/

# Option B: Using skaffold (if already set up)
skaffold build -f skaffold.yaml --file-output=build.json
# Then load into Kind:
kind load docker-image sample-app:latest
```

### 2. Deploy to Kubernetes

```bash
# With skaffold (deploys everything)
skaffold run

# Or with kubectl directly (just sample-app)
kubectl apply -f kubernetes-manifests/sample-app.yaml

# Verify deployment
kubectl get pods -l app=sample-app
kubectl logs -f deployment/sample-app
```

### 3. Verify Integration

```bash
# Port-forward to test locally
kubectl port-forward svc/sample-app 5000:5000 &
kubectl port-forward svc/sample-app-metrics 8000:8000 &

# Test the app
curl http://localhost:5000/

# Verify metrics are exposed
curl http://localhost:8000/metrics | head -20

# Kill port-forwards
kill %1 %2
```

---

## Detailed Integration Steps

### Step 1: Build and Load the Image

If using a local Kind cluster, you need to make the image available:

```bash
# Build the image locally
docker build -t sample-app:latest src/sample_app/

# Load it into the Kind cluster
kind load docker-image sample-app:latest --name=kind
```

**Note:** If pushing to a registry (e.g., Docker Hub, GCR), update the image reference in `kubernetes-manifests/sample-app.yaml` and skip the `kind load` step.

### Step 2: Deploy the Service

```bash
# Deploy using kubectl
kubectl apply -f kubernetes-manifests/sample-app.yaml

# Verify the deployment
kubectl get deployment sample-app
kubectl get pods -l app=sample-app
kubectl get svc sample-app
```

Expected output:
```
NAME         READY   UP-TO-DATE   AVAILABLE   AGE
sample-app   2/2     2            2           10s
```

### Step 3: Configure Prometheus Scraping

#### Option A: Using Pod Annotations (Recommended)

The `sample-app.yaml` already includes the required annotations:

```yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/port: "8000"
    prometheus.io/path: "/metrics"
```

If Prometheus is configured with `kubernetes_sd_config` and `relabel_configs`, it will automatically discover and scrape the sample-app metrics.

#### Option B: Manual Prometheus Configuration

If you need to manually add sample-app to Prometheus:

1. Edit the Prometheus ConfigMap:
```bash
kubectl edit configmap prometheus-config
```

2. Add to `scrape_configs`:
```yaml
- job_name: 'sample-app'
  kubernetes_sd_configs:
  - role: pod
  relabel_configs:
  - source_labels: [__meta_kubernetes_pod_label_app]
    action: keep
    regex: sample-app
  - source_labels: [__meta_kubernetes_pod_container_port_name]
    action: keep
    regex: metrics
  - source_labels: [__meta_kubernetes_pod_name]
    target_label: pod
  - source_labels: [__meta_kubernetes_namespace]
    target_label: namespace
```

3. Reload Prometheus:
```bash
kubectl apply -f prometheus-configmap.yaml
kubectl rollout restart deployment/prometheus
```

### Step 4: Configure Logstash Input

Ensure Logstash is listening on TCP port 5000 for JSON logs:

```bash
# Check the Logstash ConfigMap
kubectl get configmap logstash-config -o yaml

# If needed, update it with a TCP input:
kubectl edit configmap logstash-config
```

Add this input configuration (if not already present):

```
input {
  tcp {
    port => 5000
    codec => json
  }
}

filter {
  if [message] {
    json {
      source => "message"
    }
  }
}

output {
  elasticsearch {
    hosts => ["elasticsearch:9200"]
    index => "app-logs-%{+YYYY.MM.dd}"
  }
}
```

Restart Logstash:
```bash
kubectl rollout restart deployment/logstash
```

### Step 5: Verify Jaeger Collector

Verify the Jaeger OTLP/gRPC receiver is active:

```bash
# Check Jaeger deployment
kubectl get deployment jaeger
kubectl logs deployment/jaeger | grep 4317

# Expected output should mention OTLP/gRPC receiver on port 4317
```

---

## Testing the Full Integration

### 1. Check Prometheus Metrics

```bash
# Port-forward to Prometheus
kubectl port-forward svc/prometheus 9090:9090 &

# Open browser to http://localhost:9090
# Search for: sample_app_requests_total

# Or use curl:
curl -s http://localhost:9090/api/v1/query?query=sample_app_requests_total | jq .

# Kill port-forward
kill %1
```

### 2. Generate Traffic and Check Logs in Logstash/Kibana

```bash
# Generate traffic to the app
for i in {1..5}; do
  kubectl exec -it deployment/sample-app -- curl -s http://localhost:5000/
  sleep 1
done

# Port-forward to Kibana
kubectl port-forward svc/kibana 5601:5601 &

# Open browser to http://localhost:5601
# Create index pattern: logstash-*
# Search for sample_app logs

# Kill port-forward
kill %1
```

### 3. Check Traces in Jaeger

```bash
# Port-forward to Jaeger UI
kubectl port-forward svc/jaeger 16686:16686 &

# Open browser to http://localhost:16686
# Select service: sample_app
# View traces with trace IDs

# Kill port-forward
kill %1
```

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         sample_app Pod                          │
│                                                                  │
│  Flask App (port 5000)                                          │
│  ├── HTTP endpoints                                             │
│  └── Automatic request instrumentation                          │
│                                                                  │
│  Metrics Exporter (port 8000)                                   │
│  └── Prometheus client library                                  │
│      └── /metrics endpoint                                      │
│                                                                  │
│  JSON Logger                                                    │
│  ├── stdout (Kubernetes pod logs)                               │
│  └── TCP socket → logstash:5000                                 │
│                                                                  │
│  OpenTelemetry SDK                                              │
│  └── OTLP/gRPC Exporter → jaeger:4317                           │
│      └── Spans exported with trace/span IDs                     │
└─────────────────────────────────────────────────────────────────┘
         ↓                          ↓                          ↓
    ┌────────────┐         ┌──────────────┐        ┌─────────────┐
    │ Prometheus │         │   Logstash   │        │    Jaeger   │
    │ :9090      │         │    :5000     │        │   :16686    │
    └────────────┘         └──────────────┘        └─────────────┘
         ↓                          ↓                          ↓
    ┌────────────┐         ┌──────────────┐        ┌─────────────┐
    │  Grafana   │         │Elasticsearch │        │   UI Trace  │
    │            │         │  &  Kibana   │        │   Viewer    │
    └────────────┘         └──────────────┘        └─────────────┘
```

---

## Troubleshooting

### Metrics Not Appearing in Prometheus

1. Check if metrics endpoint is accessible:
```bash
kubectl port-forward svc/sample-app-metrics 8000:8000 &
curl http://localhost:8000/metrics
kill %1
```

2. Check Prometheus scrape config:
```bash
kubectl port-forward svc/prometheus 9090:9090 &
# Browse to http://localhost:9090/targets
# Look for sample-app job status
kill %1
```

3. Check for permission issues:
```bash
kubectl logs deployment/prometheus | grep sample-app
```

### Logs Not Going to Logstash

1. Check if app can connect to Logstash:
```bash
kubectl exec -it deployment/sample-app -- \
  python -c "import socket; s = socket.socket(); \
  s.connect(('logstash', 5000)); print('Connected!')"
```

2. Check Logstash logs:
```bash
kubectl logs deployment/logstash | grep -i tcp
```

3. Verify Logstash service is running:
```bash
kubectl get svc logstash
kubectl get pods -l app=logstash
```

### Traces Not Appearing in Jaeger

1. Check if Jaeger is accessible:
```bash
kubectl exec -it deployment/sample-app -- \
  python -c "import requests; \
  print(requests.get('http://jaeger:16686/api/services').json())"
```

2. Check Jaeger collector logs:
```bash
kubectl logs deployment/jaeger | grep -i otlp
```

3. Verify OTLP endpoint is active:
```bash
kubectl logs deployment/jaeger | grep "4317"
```

---

## Performance & Scaling

### Resource Limits

The current limits in `sample-app.yaml`:
- **CPU:** 100m request, 500m limit
- **Memory:** 128Mi request, 512Mi limit

Adjust based on your load:

```yaml
resources:
  requests:
    cpu: 200m      # Increase for higher load
    memory: 256Mi
  limits:
    cpu: 1000m
    memory: 1Gi
```

### Load Testing

Generate sustained load to test the full stack:

```bash
# Using Apache Bench
ab -n 1000 -c 10 http://sample-app:5000/

# Or using curl in a loop
for i in {1..100}; do
  curl -s http://sample-app:5000/api/process \
    -d '{"type":"test"}' -H "Content-Type: application/json" &
done
wait
```

### Scaling Replicas

The default deployment runs 2 replicas. Scale up if needed:

```bash
kubectl scale deployment/sample-app --replicas=5
```

---

## Cleanup

To remove the sample-app from the cluster:

```bash
kubectl delete -f kubernetes-manifests/sample-app.yaml

# Or remove from Kustomize
# Edit kubernetes-manifests/kustomization.yaml
# Remove the line: - sample-app.yaml
# Then: kubectl apply -k kubernetes-manifests/
```

---

## Next Steps

1. **Custom Metrics:** Add business-logic metrics to `sample_app.py`
2. **Error Tracking:** Integrate with Sentry or similar for error tracking
3. **Custom Dashboards:** Create Grafana dashboards for sample-app metrics
4. **Alerting:** Set up alert rules in Prometheus for key metrics
5. **Testing:** Add integration tests that verify the whole stack works end-to-end

---

## References

- [sample-app README](../src/sample_app/README.md)
- [Prometheus Documentation](https://prometheus.io/docs/)
- [Jaeger Documentation](https://www.jaegertracing.io/docs/)
- [Logstash Documentation](https://www.elastic.co/guide/en/logstash/current/index.html)
- [OpenTelemetry Python](https://opentelemetry.io/docs/instrumentation/python/)
