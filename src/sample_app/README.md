# Sample App - Full Observability Demo

A production-ready Python Flask application demonstrating complete observability integration with:
- **Prometheus metrics** on port 8000 at `/metrics`
- **Structured JSON logs** sent to Logstash over TCP
- **OpenTelemetry traces** exported to Jaeger via OTLP/gRPC

## Features

### Metrics (Prometheus)
Exposes the following metrics on `http://sample-app:8000/metrics`:
- `sample_app_requests_total` - Total HTTP requests by method, endpoint, and status
- `sample_app_request_duration_seconds` - Request latency histogram
- `sample_app_active_requests` - Gauge of currently active requests
- `sample_app_processed_items_total` - Business metric: total items processed by type and status

### Logs (JSON over TCP to Logstash)
Emits structured JSON logs to Logstash on port 5000 containing:
- `timestamp` - Unix epoch timestamp
- `severity` - Log level (INFO, ERROR, WARNING, etc.)
- `name` - Logger name (sample_app)
- `message` - Log message
- `trace_id` - OpenTelemetry trace ID
- `span_id` - OpenTelemetry span ID

Also logs to stdout for Kubernetes log aggregation.

### Tracing (OpenTelemetry to Jaeger)
Sends traces to Jaeger OTLP/gRPC collector on `http://jaeger:4317` with:
- Flask HTTP instrumentation (automatic request tracing)
- Structured span data with trace/span IDs propagated to logs
- Batch span processor for efficient export

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `5000` | HTTP server port |
| `METRICS_PORT` | `8000` | Prometheus metrics port |
| `LOGSTASH_HOST` | `logstash` | Logstash hostname for log shipping |
| `LOGSTASH_TCP_PORT` | `5000` | Logstash TCP port |
| `JAEGER_ENDPOINT` | `http://jaeger:4317` | Jaeger OTLP/gRPC endpoint |

## Endpoints

### Health & Status
- `GET /` - Health check, returns service info

### API
- `POST /api/process` - Process an item (accepts JSON with `type` field)
- `GET /api/error` - Trigger an intentional error (for testing error tracking)

### Observability
- `GET /metrics` - Prometheus metrics (handled automatically by prometheus_client)

## Docker Build

```bash
docker build -t sample-app:latest -f src/sample_app/Dockerfile src/sample_app/
```

## Kubernetes Deployment

```bash
# Deploy sample app
kubectl apply -f kubernetes-manifests/sample-app.yaml

# Verify deployment
kubectl get pods -l app=sample-app
kubectl logs -f deployment/sample-app

# Port-forward for local testing
kubectl port-forward svc/sample-app 5000:5000 &
kubectl port-forward svc/sample-app-metrics 8000:8000 &

# Test endpoints
curl http://localhost:5000/
curl -X POST http://localhost:5000/api/process -H "Content-Type: application/json" -d '{"type":"test"}'
curl http://localhost:8000/metrics
```

## Integration with Observability Stack

### Prometheus Configuration
Add to Prometheus scrape configs:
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
```

Or use existing Prometheus discovery with pod annotations:
```yaml
metadata:
  annotations:
    prometheus.io/scrape: "true"
    prometheus.io/port: "8000"
    prometheus.io/path: "/metrics"
```

### Logstash Configuration
Configure Logstash to listen on TCP port 5000:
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
    index => "logs-%{+YYYY.MM.dd}"
  }
}
```

### Jaeger Configuration
Jaeger should be running with OTLP/gRPC receiver (default port 4317):
```bash
# Already configured in the microservices-demo stack
# No additional configuration needed
```

## Testing

### Generate Metrics
```bash
# Multiple requests will increment counters
for i in {1..10}; do
  curl -s http://localhost:5000/ | jq .
  sleep 1
done

# Check metrics
curl -s http://localhost:8000/metrics | grep sample_app
```

### Monitor Logs in Logstash/Kibana
```bash
# Logs are automatically sent to Logstash on port 5000
# View in Kibana at http://localhost:5601
```

### View Traces in Jaeger
```bash
# Traces appear automatically in Jaeger UI
# Access at http://localhost:16686
# Search for service "sample_app"
```

## Load Testing

The app includes an automated load generator that:
- Makes requests every 5 seconds
- Generates synthetic traffic for metrics/traces
- Can be disabled by commenting out the load_thread in main

To generate more traffic manually:
```bash
# In a loop
while true; do
  curl -X POST http://localhost:5000/api/process \
    -H "Content-Type: application/json" \
    -d '{"type":"load-test"}' &
  sleep 0.5
done
```

## Architecture

```
sample_app (Flask)
├── Prometheus client library
│   └── Metrics on :8000/metrics
├── Python JSON Logger
│   ├── stdout (console)
│   └── TCP socket → logstash:5000
└── OpenTelemetry SDK
    ├── Flask auto-instrumentation
    └── OTLP/gRPC exporter → jaeger:4317
```

## Development

### Local Testing Without Docker
```bash
# Install dependencies
pip install -r src/sample_app/requirements.txt

# Set env vars
export PORT=5000
export METRICS_PORT=8000
export LOGSTASH_HOST=localhost
export LOGSTASH_TCP_PORT=5000
export JAEGER_ENDPOINT=http://localhost:4317

# Run app
python src/sample_app/sample_app.py
```

### Environment-Specific Notes
- **Dev/Local:** Set `LOGSTASH_HOST=localhost` and `JAEGER_ENDPOINT=http://localhost:4317`
- **Kubernetes:** Uses service DNS names (logstash, jaeger) automatically
- **Graceful degradation:** App continues to function if Logstash or Jaeger is unavailable

## Security

- Runs as non-root user (1000)
- Read-only root filesystem
- No privilege escalation
- Minimal capabilities
- Health checks included
