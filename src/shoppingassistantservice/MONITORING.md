# Shopping Assistant Service - Monitoring Instrumentation

This service includes comprehensive monitoring capabilities using logging, metrics, and distributed tracing.

## Features

### 1. **Structured Logging**
- Console logging (always enabled)
- Optional Logstash integration for centralized log shipping
- Automatic trace ID correlation

### 2. **Prometheus Metrics**
- HTTP request counter (by method, endpoint, status code)
- Request duration histogram
- Incident tracking counters and histograms
- Metrics exposed at `/metrics` endpoint

### 3. **OpenTelemetry Tracing**
- Distributed tracing with OTLP export
- Automatic Flask request instrumentation
- Custom span creation support

## Configuration

All monitoring features work out-of-the-box with sensible defaults. Optional configuration via environment variables:

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `LOGSTASH_HOST` | Logstash server hostname | None (console only) |
| `LOGSTASH_PORT` | Logstash server port | 5000 |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | OpenTelemetry collector endpoint | http://localhost:4317 |

## Endpoints

- `POST /` - Main shopping assistant endpoint (RAG-based product recommendations)
- `GET /metrics` - Prometheus metrics endpoint

## Usage Examples

### With Docker

```bash
# Build the image
docker build -t shoppingassistantservice .

# Run without external monitoring (console logging only)
docker run -p 8080:8080 \
  -e PROJECT_ID=your-project \
  -e REGION=us-central1 \
  -e ALLOYDB_DATABASE_NAME=your-db \
  -e ALLOYDB_TABLE_NAME=products \
  -e ALLOYDB_CLUSTER_NAME=your-cluster \
  -e ALLOYDB_INSTANCE_NAME=your-instance \
  -e ALLOYDB_SECRET_NAME=your-secret \
  shoppingassistantservice

# Run with full monitoring stack
docker run -p 8080:8080 \
  -e PROJECT_ID=your-project \
  -e REGION=us-central1 \
  -e ALLOYDB_DATABASE_NAME=your-db \
  -e ALLOYDB_TABLE_NAME=products \
  -e ALLOYDB_CLUSTER_NAME=your-cluster \
  -e ALLOYDB_INSTANCE_NAME=your-instance \
  -e ALLOYDB_SECRET_NAME=your-secret \
  -e LOGSTASH_HOST=logstash.example.com \
  -e LOGSTASH_PORT=5000 \
  -e OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317 \
  shoppingassistantservice
```

### With Docker Compose

Create a `docker-compose.yml` file:

```yaml
version: '3.8'

services:
  shoppingassistantservice:
    build: .
    ports:
      - "8080:8080"
    environment:
      - PROJECT_ID=your-project
      - REGION=us-central1
      - ALLOYDB_DATABASE_NAME=your-db
      - ALLOYDB_TABLE_NAME=products
      - ALLOYDB_CLUSTER_NAME=your-cluster
      - ALLOYDB_INSTANCE_NAME=your-instance
      - ALLOYDB_SECRET_NAME=your-secret
      # Optional monitoring configuration
      - LOGSTASH_HOST=logstash
      - LOGSTASH_PORT=5000
      - OTEL_EXPORTER_OTLP_ENDPOINT=http://otel-collector:4317
    depends_on:
      - logstash
      - otel-collector

  # Optional: Logstash for log aggregation
  logstash:
    image: docker.elastic.co/logstash/logstash:8.11.0
    ports:
      - "5000:5000"
    volumes:
      - ./logstash.conf:/usr/share/logstash/pipeline/logstash.conf

  # Optional: OpenTelemetry Collector for traces
  otel-collector:
    image: otel/opentelemetry-collector:latest
    command: ["--config=/etc/otel-collector-config.yaml"]
    ports:
      - "4317:4317"  # OTLP gRPC receiver
      - "4318:4318"  # OTLP HTTP receiver
    volumes:
      - ./otel-collector-config.yaml:/etc/otel-collector-config.yaml

  # Optional: Prometheus for metrics scraping
  prometheus:
    image: prom/prometheus:latest
    ports:
      - "9090:9090"
    volumes:
      - ./prometheus.yml:/etc/prometheus/prometheus.yml
    command:
      - '--config.file=/etc/prometheus/prometheus.yml'
```

### Prometheus Configuration

Create `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s

scrape_configs:
  - job_name: 'shoppingassistantservice'
    static_configs:
      - targets: ['shoppingassistantservice:8080']
    metrics_path: '/metrics'
```

### Logstash Configuration

Create `logstash.conf`:

```conf
input {
  tcp {
    port => 5000
    codec => json_lines
  }
}

output {
  elasticsearch {
    hosts => ["elasticsearch:9200"]
    index => "shoppingassistant-logs-%{+YYYY.MM.dd}"
  }
  stdout { codec => rubydebug }
}
```

### OpenTelemetry Collector Configuration

Create `otel-collector-config.yaml`:

```yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:

exporters:
  logging:
    loglevel: debug
  # Add your trace backend here (Jaeger, Zipkin, etc.)
  jaeger:
    endpoint: jaeger:14250
    tls:
      insecure: true

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [logging, jaeger]
```

## Accessing Metrics

Once the service is running, you can access metrics at:

```bash
curl http://localhost:8080/metrics
```

Sample metrics output:
```
# HELP http_requests_total Total HTTP requests
# TYPE http_requests_total counter
http_requests_total{endpoint="/",method="POST",status_code="200"} 42.0

# HELP http_request_duration_seconds HTTP request duration
# TYPE http_request_duration_seconds histogram
http_request_duration_seconds_bucket{endpoint="/",method="POST",le="0.005"} 0.0
http_request_duration_seconds_bucket{endpoint="/",method="POST",le="0.01"} 1.0
...
```

## Development

### Local Development

```bash
# Install dependencies
pip install -r requirements.txt

# Run locally (monitoring disabled by default)
python shoppingassistantservice.py

# Run with monitoring
export LOGSTASH_HOST=localhost
export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
python shoppingassistantservice.py
```

### Updating Dependencies

```bash
# Edit requirements.in to add/update packages
# Then regenerate requirements.txt:
pip install uv
uv pip compile requirements.in -o requirements.txt
```

## Monitoring Stack Components

1. **Logs**: Structured JSON logs sent to Logstash (optional)
2. **Metrics**: Prometheus metrics exposed at `/metrics`
3. **Traces**: OpenTelemetry traces sent to OTLP collector (optional)

## Troubleshooting

### Metrics not appearing
- Ensure the service is receiving requests
- Check `/metrics` endpoint: `curl http://localhost:8080/metrics`

### Logs not reaching Logstash
- Verify LOGSTASH_HOST is set correctly
- Check Logstash is listening on the configured port
- Review console logs for connection errors

### Traces not appearing
- Verify OTEL_EXPORTER_OTLP_ENDPOINT is set correctly
- Ensure OpenTelemetry collector is running
- Check collector logs for received traces

## Architecture

```
┌─────────────────────────────────────┐
│  Shopping Assistant Service         │
│  ┌──────────────────────────────┐  │
│  │  Flask App                   │  │
│  │  - /            (POST)       │  │
│  │  - /metrics     (GET)        │  │
│  └──────────────────────────────┘  │
│              │                      │
│              ├─── Logging ──────────┼──► Logstash ──► Elasticsearch
│              │                      │
│              ├─── Metrics ──────────┼──► Prometheus
│              │                      │
│              └─── Traces  ──────────┼──► OTLP Collector ──► Jaeger/Zipkin
└─────────────────────────────────────┘
```

## License

Apache License 2.0
