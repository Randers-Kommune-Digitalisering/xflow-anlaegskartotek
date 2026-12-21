
"""
Centralized Werkzeug logging configuration.
"""

import sys
import logging
import re

from werkzeug import serving
from prometheus_client import Gauge, Counter, Summary

# Prometheus metrics

# Availability metrics
is_ready_gauge = Gauge(
    "is_ready",
    "1 - app is running, 0 - app is down",
    labelnames=["error_type", "job_name"],
)

last_updated_gauge = Gauge(
    "last_updated_ms",
    "Timestamp in milliseconds of the last time the app's availability was updated",
)

# Dependency metrics
is_available_gauge = Gauge(
    "is_available",
    "1 - dependency is available, 0 - dependency is not available",
    labelnames=["dependency_name"],
)

# Job metrics
job_start_counter = Counter(
    "job_start",
    "Number of times a job has started",
    labelnames=["job_name"],
)

job_complete_counter = Counter(
    "job_complete",
    "Number of times a job has completed",
    labelnames=["job_name", "status"],
)

job_duration_summary = Summary(
    "job_duration_s",
    "Duration of a job in seconds",
    labelnames=["job_name", "status"],
)

# HTTP metrics
http_error_counter = Counter(
    "http_error",
    "Number of HTTP server errors",
    labelnames=["endpoint", "status"],
)


def set_logging_configuration(debug: bool = False) -> None:
    """
    Configure centralized application logging.

    :param debug: Whether debug logging should be enabled.
    """
    log_level = logging.DEBUG if debug else logging.INFO

    logging.basicConfig(
        stream=sys.stdout,
        level=log_level,
        format=(
            "[%(asctime)s] %(levelname)s - %(name)s - "
            "%(module)s:%(funcName)s - %(message)s"
        ),
        datefmt="%d-%m-%Y %H:%M:%S",
    )

    _disable_endpoint_logs(("/metrics", "/healthz"))


def _disable_endpoint_logs(disabled_endpoints: tuple) -> None:
    """
    Disable Werkzeug request logging for selected endpoints.

    :param disabled_endpoints: Endpoints excluded from request logging.
    """
    parent_log_request = serving.WSGIRequestHandler.log_request

    def _log_request(
            self: serving.WSGIRequestHandler,
            *args: object,
            **kwargs: object,
    ) -> None:
        """Log the request unless it matches a disabled endpoint."""
        if not any(
            re.match(f"{endpoint}$", self.path)
            for endpoint in disabled_endpoints
        ):
            parent_log_request(self, *args, **kwargs)

    serving.WSGIRequestHandler.log_request = _log_request


def count_error(error: Exception) -> None:
    """
    Log an application error.

    :param error: The exception that occurred.
    """
    logging.getLogger(__name__).exception(
        "Application error: %s",
        error,
        exc_info=error,
    )
