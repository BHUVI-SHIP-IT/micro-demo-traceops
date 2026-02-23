import logging
import os
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.semconv.resource import ResourceAttributes
from opentelemetry.instrumentation.flask import FlaskInstrumentor
from contextlib import contextmanager
from typing import Optional, Dict, Any
from functools import wraps
import time

logger = logging.getLogger(__name__)

class TraceExporter:
    def __init__(self, service_name: str, otlp_endpoint: str = "http://localhost:4317"):
        resource = Resource(attributes={
            ResourceAttributes.SERVICE_NAME: service_name,
            ResourceAttributes.SERVICE_VERSION: "1.0.0"
        })

        provider = TracerProvider(resource=resource)

        otlp_exporter = OTLPSpanExporter(
            endpoint=otlp_endpoint,
            insecure=True
        )

        processor = BatchSpanProcessor(otlp_exporter)
        provider.add_span_processor(processor)

        trace.set_tracer_provider(provider)

        self.tracer = trace.get_tracer(__name__)
        logger.info(f"TraceExporter initialized for {service_name}")

    @contextmanager
    def start_span(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        with self.tracer.start_as_current_span(name) as span:
            if attributes:
                for key, value in attributes.items():
                    span.set_attribute(key, value)

            try:
                yield span
            except Exception as e:
                span.set_attribute("error", True)
                span.set_attribute("error.type", type(e).__name__)
                span.set_attribute("error.message", str(e))
                span.record_exception(e)
                raise

    def get_current_trace_id(self) -> Optional[str]:
        span = trace.get_current_span()
        if span and span.get_span_context().is_valid:
            return format(span.get_span_context().trace_id, '032x')
        return None

    def get_current_span_id(self) -> Optional[str]:
        span = trace.get_current_span()
        if span and span.get_span_context().is_valid:
            return format(span.get_span_context().span_id, '016x')
        return None


# Global tracer instance
_trace_exporter = None


def setup_tracing(service_name: str = "shoppingassistantservice", 
                  otlp_endpoint: Optional[str] = None):
    """
    Setup OpenTelemetry tracing for the application.
    
    Args:
        service_name: Name of the service for tracing
        otlp_endpoint: OTLP collector endpoint (e.g., "http://localhost:4317")
                      If None, will try to read from OTEL_EXPORTER_OTLP_ENDPOINT env var
    """
    global _trace_exporter
    
    if otlp_endpoint is None:
        otlp_endpoint = os.getenv('OTEL_EXPORTER_OTLP_ENDPOINT', 'http://localhost:4317')
    
    try:
        _trace_exporter = TraceExporter(service_name=service_name, otlp_endpoint=otlp_endpoint)
        logger.info(f"Tracing configured for {service_name} with endpoint {otlp_endpoint}")
    except Exception as e:
        logger.warning(f"Failed to setup tracing: {e}. Continuing without tracing.")
        _trace_exporter = None
    
    return _trace_exporter


def instrument_flask_app(app):
    """
    Automatically instrument a Flask app for tracing.
    
    Args:
        app: Flask application instance
    """
    try:
        FlaskInstrumentor().instrument_app(app)
        logger.info("Flask app instrumented for tracing")
    except Exception as e:
        logger.warning(f"Failed to instrument Flask app: {e}")


def trace_request(f):
    """
    Decorator to trace a Flask endpoint.
    
    Usage:
        @app.route('/endpoint')
        @trace_request
        def endpoint():
            return {'status': 'ok'}
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        global _trace_exporter
        
        if _trace_exporter is None:
            # Tracing not configured, just call the function
            return f(*args, **kwargs)
        
        from flask import request
        
        # Create a span for this request
        span_name = f"{request.method} {request.path}"
        attributes = {
            "http.method": request.method,
            "http.url": request.url,
            "http.target": request.path,
        }
        
        with _trace_exporter.start_span(span_name, attributes=attributes) as span:
            try:
                result = f(*args, **kwargs)
                
                # Determine status code
                status_code = 200
                if isinstance(result, tuple) and len(result) > 1:
                    status_code = result[1]
                elif hasattr(result, 'status_code'):
                    status_code = result.status_code
                
                span.set_attribute("http.status_code", status_code)
                
                return result
            except Exception as e:
                span.set_attribute("http.status_code", 500)
                raise
    
    return decorated_function


def create_span(name: str, attributes: Optional[Dict[str, Any]] = None):
    """
    Create a custom span for tracing specific operations.
    
    Usage:
        with create_span("database_query", {"query": "SELECT ..."}) as span:
            # Your code here
            pass
    """
    global _trace_exporter
    
    if _trace_exporter:
        return _trace_exporter.start_span(name, attributes)
    else:
        # Return a no-op context manager
        from contextlib import nullcontext
        return nullcontext()
