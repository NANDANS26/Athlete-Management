"""
Athlete Management Platform - Centralized Structured Logging
Provides JSON and human-readable logging with asynchronous request correlation
and automatic redaction of sensitive credentials and telemetry.
"""

import json
import logging
import re
import sys
import contextvars
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from backend.app.core.config import settings

# Thread-safe and async-task-safe correlation ID context variable
correlation_id_ctx: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="system")

SENSITIVE_KEY_PATTERNS = re.compile(
    r"(password|secret|token|jwt|auth|access_token|refresh_token|cookie|api_key|credential|ssn|private)",
    re.IGNORECASE,
)

SENSITIVE_QUERY_PATTERNS = re.compile(
    r"((?:token|secret|key|code|password|auth)=)[^&]+",
    re.IGNORECASE,
)


def get_current_correlation_id() -> str:
    """Retrieve the current active correlation ID from context."""
    return correlation_id_ctx.get()


get_correlation_id = get_current_correlation_id


def set_current_correlation_id(corr_id: str) -> None:
    """Set the active correlation ID in context."""
    correlation_id_ctx.set(corr_id)


def sanitize_url(url: str) -> str:
    """Redact sensitive query parameter values from URL paths."""
    if not url or "?" not in url:
        return url
    path, query = url.split("?", 1)
    sanitized_query = SENSITIVE_QUERY_PATTERNS.sub(r"\1[REDACTED]", query)
    return f"{path}?{sanitized_query}"


def sanitize_log_dict(d: Dict[str, Any]) -> Dict[str, Any]:
    """Recursively redact sensitive key-values from logging dictionaries."""
    sanitized = {}
    for k, v in d.items():
        if SENSITIVE_KEY_PATTERNS.search(k):
            sanitized[k] = "[REDACTED]"
        elif isinstance(v, dict):
            sanitized[k] = sanitize_log_dict(v)
        elif isinstance(v, (list, tuple)):
            sanitized[k] = [
                sanitize_log_dict(item) if isinstance(item, dict) else item
                for item in v
            ]
        else:
            sanitized[k] = v
    return sanitized


class StructuredJsonFormatter(logging.Formatter):
    """
    Format log records as structured, single-line JSON objects suitable for
    modern log collectors (Vector, Fluentbit, CloudWatch, Datadog).
    """

    def format(self, record: logging.LogRecord) -> str:
        corr_id = getattr(record, "correlation_id", None) or get_current_correlation_id()

        payload: Dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "event": record.getMessage(),
            "environment": settings.ENVIRONMENT,
            "correlation_id": corr_id,
        }

        # Include structured HTTP metadata if attached to log record
        http_meta = {}
        for attr, key in [
            ("http_method", "method"),
            ("request_method", "method"),
            ("http_path", "path"),
            ("request_path", "path"),
            ("http_status", "status_code"),
            ("status_code", "status_code"),
            ("duration_ms", "duration_ms"),
            ("client_ip", "client_ip"),
        ]:
            val = getattr(record, attr, None)
            if val is not None and key not in http_meta:
                http_meta[key] = sanitize_url(val) if key == "path" else val
                payload[attr] = http_meta[key]

        if http_meta:
            payload["http"] = http_meta

        # Include exception information
        if record.exc_info:
            exc_type = record.exc_info[0]
            exc_val = record.exc_info[1]
            payload["exception_type"] = exc_type.__name__ if exc_type else "Exception"
            payload["exception_message"] = str(exc_val) if exc_val else ""
            if settings.DEBUG:
                payload["stack_trace"] = self.formatException(record.exc_info)

        return json.dumps(payload, default=str)


class StandardTextFormatter(logging.Formatter):
    """
    Human-readable log formatter for local development terminals.
    """

    def format(self, record: logging.LogRecord) -> str:
        if not hasattr(record, "correlation_id"):
            record.correlation_id = get_current_correlation_id()
        return super().format(record)


class CorrelationIdFilter(logging.Filter):
    """Ensure every log record carries correlation_id attribute."""

    def filter(self, record: logging.LogRecord) -> bool:
        if not hasattr(record, "correlation_id") or not record.correlation_id:
            record.correlation_id = get_current_correlation_id()
        return True


def setup_logging():
    """Initialize root and application loggers based on configuration settings."""
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)

    use_json = (settings.LOG_FORMAT.lower() == "json") or settings.is_production

    if use_json:
        formatter = StructuredJsonFormatter()
    else:
        formatter = StandardTextFormatter(
            fmt="%(asctime)s [%(levelname)s] [%(name)s] [corr_id=%(correlation_id)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(formatter)
    handler.addFilter(CorrelationIdFilter())

    root_logger = logging.getLogger()
    root_logger.setLevel(log_level)
    root_logger.handlers = [handler]

    # Silence overly verbose third-party loggers
    logging.getLogger("uvicorn.access").setLevel(logging.WARNING)
    logging.getLogger("sqlalchemy.engine").setLevel(logging.WARNING)


logger = logging.getLogger("athlete_management")
