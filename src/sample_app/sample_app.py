#!/usr/bin/env python3
"""
Sample application demonstrating full observability stack integration:
- Prometheus metrics on port 8000 (/metrics endpoint)
- Structured JSON logs sent to Logstash over TCP
- OpenTelemetry traces exported to Jaeger via OTLP/gRPC
"""

import os
import sys
import json
import logging
import socket
import threading
import time
from datetime import datetime
from pythonjsonlogger import jsonlogger

# Prometheus metrics
from prometheus_client import Counter, Histogram, Gauge, start_http_server

# OpenTelemetry
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from opentelemetry.instrumentation.wsgi import OpenTelemetryMiddleware
from opentelemetry.instrumentation.requests import RequestsInstrumentor

# Flask for HTTP endpoints
from flask import Flask, jsonify, request

# ============================================================================
# Configuration from Environment
# ============================================================================

JAEGER_ENDPOINT = os.getenv("JAEGER_ENDPOINT", "http://jaeger:4317")
LOGSTASH_HOST = os.getenv("LOGSTASH_HOST", "logstash")
LOGSTASH_TCP_PORT = int(os.getenv("LOGSTASH_TCP_PORT", "5000"))
APP_PORT = int(os.getenv("PORT", "5000"))
METRICS_PORT = int(os.getenv("METRICS_PORT", "8000"))

# ============================================================================
# Structured JSON Logger (to TCP/Logstash)
# ============================================================================

class LogstashHandler(logging.Handler):
    """Handler that sends JSON logs to Logstash over TCP."""
    
    def __init__(self, host, port):
        super().__init__()
        self.host = host
        self.port = port
        self.socket = None
        self._connect()
    
    def _connect(self):
        """Connect to Logstash TCP socket."""
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
        except (socket.error, OSError) as e:
            print(f"Warning: Failed to connect to Logstash at {self.host}:{self.port}: {e}", file=sys.stderr)
            self.socket = None
    
    def emit(self, record):
        """Send JSON log record to Logstash."""
        try:
            if not self.socket:
                self._connect()
            
            log_entry = self.format(record)
            if self.socket:
                self.socket.send((log_entry + '\n').encode('utf-8'))
        except (socket.error, OSError) as e:
            # Reconnect on error
            self.socket = None
            print(f"Warning: Logstash send failed: {e}", file=sys.stderr)
        except Exception as e:
            self.handleError(record)

def setup_logger():
    """Configure JSON logger with TCP Logstash backend."""
    logger = logging.getLogger("sample_app")
    logger.setLevel(logging.INFO)
    
    # Console handler (stdout)
    console_handler = logging.StreamHandler(sys.stdout)
    console_formatter = jsonlogger.JsonFormatter(
        '%(timestamp)s %(severity)s %(name)s %(message)s %(trace_id)s %(span_id)s'
    )
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    # Logstash TCP handler
    try:
        logstash_handler = LogstashHandler(LOGSTASH_HOST, LOGSTASH_TCP_PORT)
        logstash_formatter = jsonlogger.JsonFormatter(
            '%(timestamp)s %(severity)s %(name)s %(message)s %(trace_id)s %(span_id)s'
        )
        logstash_handler.setFormatter(logstash_formatter)
        logger.addHandler(logstash_handler)
    except Exception as e:
        print(f"Warning: Could not set up Logstash handler: {e}", file=sys.stderr)
    
    return logger

# ============================================================================
# OpenTelemetry Setup (Tracing to Jaeger)
# ============================================================================

def setup_tracing():
    """Configure OpenTelemetry with Jaeger OTLP/gRPC exporter."""
    try:
        otlp_exporter = OTLPSpanExporter(endpoint=JAEGER_ENDPOINT, insecure=True)
        trace_provider = TracerProvider()
        trace_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        trace.set_tracer_provider(trace_provider)
        return trace.get_tracer(__name__)
    except Exception as e:
        print(f"Warning: Failed to setup tracing: {e}", file=sys.stderr)
        return None

# ============================================================================
# Prometheus Metrics
# ============================================================================

# Request counter
requests_total = Counter(
    'sample_app_requests_total',
    'Total HTTP requests',
    ['method', 'endpoint', 'status']
)

# Request latency histogram
request_duration_seconds = Histogram(
    'sample_app_request_duration_seconds',
    'HTTP request latency in seconds',
    ['method', 'endpoint']
)

# Active request gauge
active_requests = Gauge(
    'sample_app_active_requests',
    'Number of active requests'
)

# Custom business metric
processed_items = Counter(
    'sample_app_processed_items_total',
    'Total items processed',
    ['item_type', 'status']
)

# ============================================================================
# Flask Application
# ============================================================================

app = Flask(__name__)
logger = setup_logger()
tracer = setup_tracing()

# Instrument Flask with OpenTelemetry
if tracer:
    FlaskInstrumentor().instrument_app(app)

@app.before_request
def before_request():
    """Track active requests."""
    active_requests.inc()
    request.start_time = time.time()
    
    # Add trace ID and span ID from OpenTelemetry context to logs
    span = trace.get_current_span()
    request.trace_id = f"{span.get_span_context().trace_id:032x}" if span else "none"
    request.span_id = f"{span.get_span_context().span_id:016x}" if span else "none"

@app.after_request
def after_request(response):
    """Track request metrics."""
    active_requests.dec()
    
    duration = time.time() - request.start_time
    request_duration_seconds.labels(
        method=request.method,
        endpoint=request.path
    ).observe(duration)
    
    requests_total.labels(
        method=request.method,
        endpoint=request.path,
        status=response.status_code
    ).inc()
    
    return response

@app.route("/", methods=["GET"])
def index():
    """Health check endpoint."""
    with tracer.start_as_current_span("index") if tracer else DummySpan():
        logger.info("Index endpoint called", extra={
            "trace_id": request.trace_id,
            "span_id": request.span_id
        })
        processed_items.labels(item_type="index_call", status="success").inc()
        return jsonify({
            "status": "healthy",
            "service": "sample_app",
            "version": "1.0.0",
            "trace_id": request.trace_id
        })

@app.route("/api/process", methods=["POST"])
def process_item():
    """Process an item and track it."""
    with tracer.start_as_current_span("process_item") if tracer else DummySpan() as span:
        data = request.get_json() or {}
        item_type = data.get("type", "unknown")
        
        logger.info(f"Processing item of type: {item_type}", extra={
            "trace_id": request.trace_id,
            "span_id": request.span_id,
            "item_type": item_type
        })
        
        # Simulate processing
        time.sleep(0.1)
        
        processed_items.labels(item_type=item_type, status="success").inc()
        
        return jsonify({
            "status": "processed",
            "item_type": item_type,
            "trace_id": request.trace_id
        }), 200

@app.route("/api/error", methods=["GET"])
def trigger_error():
    """Intentionally trigger an error for testing."""
    with tracer.start_as_current_span("trigger_error") if tracer else DummySpan():
        logger.error("Intentional error triggered", extra={
            "trace_id": request.trace_id,
            "span_id": request.span_id
        })
        processed_items.labels(item_type="error_test", status="failed").inc()
        return jsonify({"error": "Intentional error for testing"}), 500

@app.route("/metrics", methods=["GET"])
def metrics():
    """Prometheus metrics endpoint (handled by prometheus_client)."""
    pass  # Prometheus client library handles this automatically

class DummySpan:
    """Dummy context manager for when tracing is not available."""
    def __enter__(self):
        return self
    def __exit__(self, *args):
        pass

# ============================================================================
# Load Generator Thread (simulates traffic)
# ============================================================================

def generate_load():
    """Simulate periodic requests to generate metrics/traces."""
    import requests
    
    while True:
        try:
            time.sleep(5)
            # Make internal requests to generate telemetry
            requests.get(f"http://localhost:{APP_PORT}/", timeout=2)
            requests.post(
                f"http://localhost:{APP_PORT}/api/process",
                json={"type": "automated_test"},
                timeout=2
            )
        except Exception as e:
            logger.warning(f"Load generator request failed: {e}")

# ============================================================================
# Main
# ============================================================================

if __name__ == "__main__":
    # Start Prometheus metrics server (port 8000)
    try:
        start_http_server(METRICS_PORT)
        logger.info(f"Prometheus metrics server started on port {METRICS_PORT}")
    except Exception as e:
        logger.error(f"Failed to start Prometheus server: {e}")
    
    # Start load generator thread
    load_thread = threading.Thread(target=generate_load, daemon=True)
    load_thread.start()
    
    # Log startup
    logger.info("Sample app starting", extra={
        "app_port": APP_PORT,
        "metrics_port": METRICS_PORT,
        "logstash_host": LOGSTASH_HOST,
        "logstash_port": LOGSTASH_TCP_PORT,
        "jaeger_endpoint": JAEGER_ENDPOINT
    })
    
    # Start Flask app
    app.run(host="0.0.0.0", port=APP_PORT, debug=False, use_reloader=False)
