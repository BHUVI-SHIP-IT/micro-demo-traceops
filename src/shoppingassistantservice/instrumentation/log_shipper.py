import logging
import json
import socket
import requests
from datetime import datetime
from typing import Dict, Any, Optional
from queue import Queue, Empty
from threading import Thread, Event
import time

class LogstashShipper:
    def __init__(self, host: str, tcp_port: int = 5000, http_port: int = 8080,
                 service_name: str = "traceops_app", use_tcp: bool = True):
        self.host = host
        self.tcp_port = tcp_port
        self.http_port = http_port
        self.service_name = service_name
        self.use_tcp = use_tcp

        self.queue = Queue(maxsize=10000)
        self.stop_event = Event()
        self.worker_thread = None

        if self.use_tcp:
            self.socket = None
            self._connect_tcp()

    def _connect_tcp(self):
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.tcp_port))
            self.socket.settimeout(5.0)
        except Exception as e:
            logging.error(f"Failed to connect to Logstash TCP: {e}")
            self.socket = None

    def _send_tcp(self, log_entry: Dict[str, Any]):
        if not self.socket:
            self._connect_tcp()

        if self.socket:
            try:
                message = json.dumps(log_entry) + '\n'
                self.socket.sendall(message.encode('utf-8'))
            except Exception as e:
                logging.error(f"Failed to send log via TCP: {e}")
                self.socket = None

    def _send_http(self, log_entry: Dict[str, Any]):
        try:
            url = f"http://{self.host}:{self.http_port}"
            requests.post(url, json=log_entry, timeout=5)
        except Exception as e:
            logging.error(f"Failed to send log via HTTP: {e}")

    def ship_log(self, level: str, message: str, **extra):
        log_entry = {
            'timestamp': datetime.utcnow().isoformat(),
            'level': level,
            'message': message,
            'service': self.service_name,
            **extra
        }

        try:
            self.queue.put_nowait(log_entry)
        except:
            logging.warning("Log queue full, dropping message")

    def _worker(self):
        while not self.stop_event.is_set():
            try:
                log_entry = self.queue.get(timeout=1)

                if self.use_tcp:
                    self._send_tcp(log_entry)
                else:
                    self._send_http(log_entry)

                self.queue.task_done()
            except Empty:
                continue
            except Exception as e:
                logging.error(f"Worker error: {e}")

    def start(self):
        if self.worker_thread is None or not self.worker_thread.is_alive():
            self.stop_event.clear()
            self.worker_thread = Thread(target=self._worker, daemon=True)
            self.worker_thread.start()
            logging.info(f"LogstashShipper started ({'TCP' if self.use_tcp else 'HTTP'})")

    def stop(self):
        self.stop_event.set()
        if self.worker_thread:
            self.worker_thread.join(timeout=5)
        if self.socket:
            self.socket.close()
        logging.info("LogstashShipper stopped")

class StructuredLogger(logging.Handler):
    def __init__(self, shipper: LogstashShipper):
        super().__init__()
        self.shipper = shipper

    def emit(self, record):
        try:
            log_entry = {
                'level': record.levelname,
                'message': record.getMessage(),
                'logger': record.name,
                'module': record.module,
                'function': record.funcName,
                'line': record.lineno,
            }

            if hasattr(record, 'incident_id'):
                log_entry['incident_id'] = record.incident_id
            if hasattr(record, 'trace_id'):
                log_entry['trace_id'] = record.trace_id
            if hasattr(record, 'user_id'):
                log_entry['user_id'] = record.user_id

            if record.exc_info:
                log_entry['exception'] = {
                    'type': record.exc_info[0].__name__,
                    'message': str(record.exc_info[1]),
                }

            self.shipper.ship_log(**log_entry)
        except Exception:
            self.handleError(record)

def create_logger(name: str, shipper: LogstashShipper) -> logging.Logger:
    logger = logging.getLogger(name)
    logger.setLevel(logging.INFO)

    handler = StructuredLogger(shipper)
    logger.addHandler(handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    logger.addHandler(console_handler)

    return logger


# Simplified setup for environments without Logstash
def setup_logging(service_name: str = "shoppingassistantservice", 
                  logstash_host: Optional[str] = None, 
                  logstash_port: int = 5000):
    """
    Setup logging for the application.
    If logstash_host is provided, logs will be shipped to Logstash.
    Otherwise, logs will only go to console.
    """
    logger = logging.getLogger()
    logger.setLevel(logging.INFO)
    
    # Console handler (always active)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(
        logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
    )
    logger.addHandler(console_handler)
    
    # Logstash handler (optional)
    if logstash_host:
        try:
            shipper = LogstashShipper(
                host=logstash_host,
                tcp_port=logstash_port,
                service_name=service_name,
                use_tcp=True
            )
            shipper.start()
            
            structured_handler = StructuredLogger(shipper)
            logger.addHandler(structured_handler)
            logger.info(f"Logging configured with Logstash at {logstash_host}:{logstash_port}")
        except Exception as e:
            logger.warning(f"Failed to setup Logstash shipper: {e}. Continuing with console logging only.")
    else:
        logger.info("Logging configured (console only)")
    
    return logger
