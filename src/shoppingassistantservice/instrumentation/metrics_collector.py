import logging
from prometheus_client import Counter, Histogram, Gauge, Info, CollectorRegistry, generate_latest, start_http_server, CONTENT_TYPE_LATEST
from flask import Response
import time
from functools import wraps

logger = logging.getLogger(__name__)

class MetricsCollector:
    def __init__(self, service_name: str = "shoppingassistantservice"):
        self.service_name = service_name
        self.registry = CollectorRegistry()

        self.request_counter = Counter(
            'http_requests_total',
            'Total HTTP requests',
            ['method', 'endpoint', 'status_code'],
            registry=self.registry
        )

        self.request_duration = Histogram(
            'http_request_duration_seconds',
            'HTTP request duration',
            ['method', 'endpoint'],
            registry=self.registry
        )

        self.incident_counter = Counter(
            'incidents_total',
            'Total incidents detected',
            ['severity', 'status'],
            registry=self.registry
        )

        self.incident_duration = Histogram(
            'incident_processing_duration_seconds',
            'Incident processing duration',
            ['severity'],
            registry=self.registry
        )

        self.active_incidents = Gauge(
            'active_incidents',
            'Currently active incidents',
            ['severity'],
            registry=self.registry
        )

        self.service_info = Info(
            'service_info',
            'Service information',
            registry=self.registry
        )
        self.service_info.info({
            'version': '1.0.0',
            'service': service_name,
        })

    def record_request(self, method: str, endpoint: str, status_code: int, duration: float):
        self.request_counter.labels(
            method=method,
            endpoint=endpoint,
            status_code=status_code
        ).inc()

        self.request_duration.labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)

    def record_incident(self, severity: str, status: str, duration: float):
        self.incident_counter.labels(
            severity=severity,
            status=status
        ).inc()

        self.incident_duration.labels(
            severity=severity
        ).observe(duration)

    def update_active_incidents(self, severity: str, count: int):
        self.active_incidents.labels(severity=severity).set(count)

    def get_metrics(self) -> bytes:
        return generate_latest(self.registry)

    def start_server(self, port: int = 8000):
        start_http_server(port, registry=self.registry)
        logger.info(f"Metrics server started on port {port}")


# Global metrics collector instance
_metrics_collector = None


def setup_metrics(app, service_name: str = "shoppingassistantservice"):
    """
    Setup metrics collection for the Flask application.
    Adds a /metrics endpoint and creates a global metrics collector.
    """
    global _metrics_collector
    _metrics_collector = MetricsCollector(service_name=service_name)
    
    @app.route('/metrics')
    def metrics():
        return Response(_metrics_collector.get_metrics(), mimetype=CONTENT_TYPE_LATEST)
    
    logger.info(f"Metrics endpoint configured at /metrics")
    return _metrics_collector


def record_request_metrics(request_obj, status_code: int = 200, duration: float = None):
    """
    Record metrics for an HTTP request.
    
    Args:
        request_obj: Flask request object
        status_code: HTTP status code
        duration: Request duration in seconds (optional)
    """
    global _metrics_collector
    if _metrics_collector:
        if duration is None:
            duration = 0.0
        _metrics_collector.record_request(
            method=request_obj.method,
            endpoint=request_obj.path,
            status_code=status_code,
            duration=duration
        )


def metrics_middleware(f):
    """
    Decorator to automatically track metrics for Flask endpoints.
    
    Usage:
        @app.route('/endpoint')
        @metrics_middleware
        def endpoint():
            return {'status': 'ok'}
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        from flask import request, g
        
        g.start_time = time.time()
        
        try:
            response = f(*args, **kwargs)
            status_code = 200
            
            # Extract status code from response
            if isinstance(response, tuple):
                if len(response) > 1:
                    status_code = response[1]
            elif hasattr(response, 'status_code'):
                status_code = response.status_code
            
            duration = time.time() - g.start_time
            record_request_metrics(request, status_code, duration)
            
            return response
        except Exception as e:
            duration = time.time() - g.start_time
            record_request_metrics(request, 500, duration)
            raise
    
    return decorated_function
