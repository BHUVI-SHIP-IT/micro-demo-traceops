# Sample App Implementation Summary

This document outlines what has been created to integrate a complete observability-enabled sample application into your microservices-demo stack.

## What Was Created

### 1. Application Code
**Location:** `src/sample_app/`

#### `sample_app.py` (Main Application)
A production-ready Python Flask application with full instrumentation for:
- **HTTP endpoints** on port 5000:
  - `GET /` – Health check
  - `POST /api/process` – Process an item  
  - `GET /api/error` – Trigger test error
- **Prometheus metrics** on port 8000 at `/metrics`:
  - `sample_app_requests_total` – Total HTTP requests
  - `sample_app_request_duration_seconds` – Request latency histogram
  - `sample_app_active_requests` – Active request gauge
  - `sample_app_processed_items_total` – Business metric
- **JSON logging** to both stdout and Logstash TCP (port 5000)
- **OpenTelemetry tracing** to Jaeger OTLP/gRPC endpoint (http://jaeger:4317)
- **Automated load generator** – Simulates traffic every 5 seconds for testing

#### `requirements.txt`
Python dependencies including:
- Flask
- prometheus-client
- python-json-logger
- OpenTelemetry SDK + instrumentation
- grpcio (for OTLP/gRPC)

#### `Dockerfile`
Multi-stage build configuration:
- Build: Python 3.12 slim
- Runtime: Python 3.12 slim with minimal footprint
- Health checks enabled
- Ports: 5000 (HTTP), 8000 (metrics)

#### `.dockerignore`
Excludes unnecessary files from Docker builds

### 2. Kubernetes Manifests
**Location:** `kubernetes-manifests/sample-app.yaml`

Includes:
- **ServiceAccount** – Proper RBAC identity
- **Deployment** (2 replicas):
  - Pod security context (non-root, read-only filesystem)
  - Resource requests/limits (CPU: 100m/500m, Memory: 128Mi/512Mi)
  - Liveness and readiness probes
  - Environment variables for Logstash and Jaeger
  - Prometheus scrape annotations for automatic discovery
- **Service** (ClusterIP):
  - HTTP port (5000)
  - Metrics port (8000) 
- **Metrics Service** (separate for Prometheus scraping)

### 3. Integration Configurations

#### Updated `skaffold.yaml`
Added sample-app to the build artifacts:
```yaml
- image: sample-app
  context: src/sample_app
```

Now deployable via `skaffold run`

#### Updated `kubernetes-manifests/kustomization.yaml`
Added sample-app.yaml to the resources list for unified deployment

### 4. Documentation

#### `src/sample_app/README.md`
Comprehensive service documentation:
- Feature overview (metrics, logs, tracing)
- Endpoints and capabilities
- Docker build instructions
- Kubernetes deployment steps
- Integration with Prometheus, Logstash, Jaeger
- Testing procedures
- Load testing examples
- Development instructions

#### `docs/sample-app-integration.md`
Step-by-step integration guide:
1. Prerequisites checklist
2. Quick start (3 steps)
3. Detailed integration for each observability component
4. Testing procedures for metrics, logs, traces
5. Architecture diagram
6. Troubleshooting guide
7. Performance scaling recommendations
8. Cleanup instructions

### 5. Deployment Script
**Location:** `deploy-sample-app.sh`

Automated deployment wrapper supporting:
- `build` – Build Docker image
- `load` – Load into Kind cluster
- `deploy` – Deploy to Kubernetes
- `test` – Run integration tests
- `logs` – Show app logs
- `status` – Show deployment status
- `cleanup` – Remove from cluster
- `all` – Execute all steps

Includes validation of prerequisites, error handling, and colored output.

---

## Architecture & Data Flow

```
┌────────────────────────────────────────────────────────────┐
│                     sample_app Pod                         │
│  ┌──────────────────────────────────────────────────────┐  │
│  │ Flask Application                                    │  │
│  │ ├─ Port 5000: HTTP endpoints                        │  │
│  │ ├─ Port 8000: Prometheus /metrics                   │  │
│  │ └─ Automatic OpenTelemetry instrumentation         │  │
│  └──────────────────────────────────────────────────────┘  │
│         ↓                    ↓                    ↓         │
│  ┌────────────┐     ┌──────────────┐     ┌────────────┐   │
│  │ Prometheus │     │ JSON Logger  │     │ OpenTel    │   │
│  │ Client     │     │ (python-json │     │ Exporter   │   │
│  │            │     │  -logger)    │     │            │   │
│  └────────────┘     └──────────────┘     └────────────┘   │
└────────────────────────────────────────────────────────────┘
       ↓                      ↓                      ↓
   ┌───────────┐        ┌──────────┐         ┌──────────┐
   │Prometheus │        │Logstash  │         │  Jaeger  │
   │  :9090    │        │ :5000    │         │ :4317    │
   └───────────┘        └──────────┘         └──────────┘
   Metrics DB          Log Indexing          Trace DB
       ↓                      ↓                      ↓
   ┌───────────┐        ┌──────────┐         ┌──────────┐
   │  Grafana  │        │Elasticsearch      │Jaeger UI │
   │ Dashboard │        │+ Kibana           │Traces    │
   └───────────┘        └──────────┘        └──────────┘
```

---

## Quick Start

### Option 1: Automated Deployment Script (Recommended)

```bash
cd /home/sakthi/projects/microservice\ demo/microservices-demo

# Deploy and test everything
./deploy-sample-app.sh all

# Or deploy step by step
./deploy-sample-app.sh build    # Build Docker image
./deploy-sample-app.sh load     # Load into Kind
./deploy-sample-app.sh deploy   # Deploy to K8s
./deploy-sample-app.sh test     # Verify integration
```

### Option 2: Manual Deployment

```bash
# Build image
docker build -t sample-app:latest src/sample_app/

# Load into Kind
kind load docker-image sample-app:latest

# Deploy
kubectl apply -f kubernetes-manifests/sample-app.yaml

# Verify
kubectl get pods -l app=sample-app
kubectl logs -f deployment/sample-app
```

### Option 3: Using Skaffold

```bash
# Deploy entire stack including sample-app
skaffold run

# Or with auto-rebuild on code changes
skaffold dev
```

---

## Verification Checklist

After deployment, verify each component:

### ✓ Metrics in Prometheus
```bash
kubectl port-forward svc/prometheus 9090:9090 &
# Visit http://localhost:9090
# Query: sample_app_requests_total
# Should see data points
```

### ✓ Logs in Logstash/Kibana
```bash
kubectl port-forward svc/kibana 5601:5601 &
# Visit http://localhost:5601
# Create index pattern: logstash-*
# Search: name.keyword:"sample_app"
# Should see JSON log entries
```

### ✓ Traces in Jaeger
```bash
kubectl port-forward svc/jaeger 16686:16686 &
# Visit http://localhost:16686
# Service dropdown: select "sample_app"
# Should see traces with spans
```

### ✓ App Health
```bash
kubectl port-forward svc/sample-app 5000:5000 &
curl http://localhost:5000/
# Should return: {"status": "healthy", ...}
```

---

## Environment Variables (Kubernetes Injection)

The deployment automatically sets:

| Variable | Value | Purpose |
|----------|-------|---------|
| `PORT` | `5000` | HTTP server port |
| `METRICS_PORT` | `8000` | Prometheus metrics port |
| `LOGSTASH_HOST` | `logstash` | Logstash service DNS |
| `LOGSTASH_TCP_PORT` | `5000` | Logstash TCP port |
| `JAEGER_ENDPOINT` | `http://jaeger:4317` | Jaeger OTLP/gRPC endpoint |

### Custom Configuration

To change these values:

```bash
# Edit the manifest
kubectl edit deployment sample-app

# Or modify kubernetes-manifests/sample-app.yaml
# Update the env section, then:
kubectl apply -f kubernetes-manifests/sample-app.yaml
```

---

## File Structure

```
microservices-demo/
├── src/sample_app/                    # NEW: Application source
│   ├── sample_app.py                  # Main Flask app with observability
│   ├── requirements.txt               # Python dependencies
│   ├── Dockerfile                     # Container build config
│   ├── .dockerignore
│   └── README.md                      # App-specific documentation
├── kubernetes-manifests/
│   ├── sample-app.yaml                # NEW: K8s deployment manifest
│   ├── kustomization.yaml             # UPDATED: Added sample-app
│   └── [other services...]
├── docs/
│   ├── sample-app-integration.md      # NEW: Integration guide
│   └── [other docs...]
├── skaffold.yaml                      # UPDATED: Added sample-app build
├── deploy-sample-app.sh               # NEW: Automated deployment script
└── [other files...]
```

---

## Key Features Implemented

### 1. Prometheus Metrics
✅ Automatic HTTP request counting
✅ Request latency tracking (histogram)
✅ Active request gauge
✅ Custom business metrics
✅ Pod annotations for auto-discovery

### 2. Structured Logging
✅ JSON formatted logs to stdout + TCP
✅ OpenTelemetry trace ID correlation
✅ Graceful degradation if TCP unavailable
✅ Automatic reconnection on connection loss

### 3. Distributed Tracing
✅ OpenTelemetry SDK integration
✅ OTLP/gRPC exporter to Jaeger
✅ Automatic Flask instrumentation
✅ HTTP request tracing
✅ Trace/span IDs in logs for correlation

### 4. Healthchecks
✅ Kubernetes liveness probe
✅ Kubernetes readiness probe
✅ Docker health check
✅ Graceful shutdown (10s termination period)

### 5. Security
✅ Non-root user (uid 1000)
✅ Read-only root filesystem
✅ No privilege escalation
✅ Minimal Linux capabilities
✅ Resource limits enforced

---

## Next Steps

### 1. Generate Observability Data
```bash
# Port-forward and test
kubectl port-forward svc/sample-app 5000:5000 &

# Generate traffic
for i in {1..20}; do
  curl -X POST http://localhost:5000/api/process \
    -d '{"type":"test"}' \
    -H "Content-Type: application/json"
  sleep 0.5
done
```

### 2. Monitor in Real-Time

**Metrics (Prometheus/Grafana):**
```bash
kubectl port-forward svc/grafana 3000:3000 &
# Add data source: http://prometheus:9090
# Create dashboard with sample_app metrics
```

**Logs (Kibana):**
```bash
kubectl port-forward svc/kibana 5601:5601 &
# Search: name:"sample_app" in index logstash-*
# Filter by severity, trace_id, etc.
```

**Traces (Jaeger):**
```bash
kubectl port-forward svc/jaeger 16686:16686 &
# Service: sample_app
# Click traces to view spans and dependencies
```

### 3. Customize for Your Needs

- Add custom business metrics in `sample_app.py`
- Extend instrumentation with additional middleware
- Modify logging format in JSON logger config
- Add span attributes for better context
- Integrate with error tracking (Sentry, etc.)

### 4. Production Hardening

- [ ] Set up Prometheus alert rules
- [ ] Configure Kibana saved searches/dashboards
- [ ] Enable Kubernetes network policies
- [ ] Set resource quotas/limits
- [ ] Configure RBAC policies
- [ ] Add pod security policies
- [ ] Set up automated backups

---

## Troubleshooting

### Pod Won't Start
```bash
kubectl describe pod <pod-name> -l app=sample-app
kubectl logs <pod-name> --previous
```

### Metrics Not Appearing
```bash
# Test direct access
kubectl exec -it <pod-name> -- \
  curl http://localhost:8000/metrics
```

### Logs Missing
```bash
# Check Logstash connectivity
kubectl exec -it <pod-name> -- \
  python -c "import socket; print(socket.getaddrinfo('logstash', 5000))"
```

### Traces Missing
```bash
# Check Jaeger connectivity
kubectl exec -it <pod-name> -- \
  curl http://jaeger:16686/api/services
```

---

## Support & Documentation

- **App docs:** [src/sample_app/README.md](../src/sample_app/README.md)
- **Integration guide:** [docs/sample-app-integration.md](sample-app-integration.md)
- **Deployment script:** [deploy-sample-app.sh](../deploy-sample-app.sh)

For detailed troubleshooting, see the integration guide at `docs/sample-app-integration.md`.
