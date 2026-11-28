"""
Athlete Management Platform - HTTP Middleware
Request correlation ID injection, asynchronous context propagation,
sanitized path logging, latency tracking, and Prometheus metrics collection.
"""

import re
import time
import uuid
import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from backend.app.core.logging import (
    correlation_id_ctx,
    set_current_correlation_id,
    sanitize_url,
)
from backend.app.core.metrics import (
    HTTP_REQUESTS_TOTAL,
    HTTP_REQUEST_DURATION_SECONDS,
    HTTP_REQUESTS_IN_PROGRESS,
    HTTP_ERRORS_TOTAL,
    extract_route_template,
)

logger = logging.getLogger("athlete_management.http")

CORRELATION_ID_REGEX = re.compile(r"^[a-zA-Z0-9_\-]{1,64}$")


def validate_or_generate_correlation_id(incoming_id: str | None) -> str:
    """
    Validate incoming correlation ID header.
    Rejects malformed, overlong, or malicious headers and generates a standard UUID4 hex.
    """
    if incoming_id and CORRELATION_ID_REGEX.match(incoming_id):
        return incoming_id
    return uuid.uuid4().hex


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        raw_header = request.headers.get("X-Correlation-ID")
        corr_id = validate_or_generate_correlation_id(raw_header)

        # Set in async context variable and request state
        token = correlation_id_ctx.set(corr_id)
        request.state.correlation_id = corr_id

        start_time = time.perf_counter()
        status_code = 500

        try:
            response: Response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as exc:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            clean_path = sanitize_url(str(request.url.path))
            logger.error(
                f"HTTP {request.method} {clean_path} failed with {exc.__class__.__name__} after {duration_ms:.2f}ms",
                extra={
                    "http_method": request.method,
                    "http_path": clean_path,
                    "http_status": 500,
                    "duration_ms": duration_ms,
                    "correlation_id": corr_id,
                },
                exc_info=True,
            )
            raise exc
        finally:
            duration_ms = round((time.perf_counter() - start_time) * 1000, 2)
            clean_path = sanitize_url(str(request.url.path))

            # Attach headers to response if response object is available
            if "response" in locals() and response is not None:
                response.headers["X-Correlation-ID"] = corr_id
                response.headers["X-Process-Time"] = f"{duration_ms / 1000:.4f}s"

            # Log request completion (suppress noisy health polling from flooding info logs)
            if not clean_path.endswith("/health") and not clean_path.endswith("/health/live"):
                logger.info(
                    f"HTTP {request.method} {clean_path} -> {status_code} ({duration_ms:.2f}ms)",
                    extra={
                        "http_method": request.method,
                        "http_path": clean_path,
                        "http_status": status_code,
                        "duration_ms": duration_ms,
                        "correlation_id": corr_id,
                    },
                )

            # Reset context variable to prevent context leakage across recycled event-loop threads
            correlation_id_ctx.reset(token)


class PrometheusMetricsMiddleware(BaseHTTPMiddleware):
    """
    Middleware that collects HTTP traffic metrics with bounded, low-cardinality labels.
    Uses route templates rather than raw paths to prevent metric explosion.
    """

    async def dispatch(self, request: Request, call_next):
        # Exclude /metrics from instrumenting itself
        if request.url.path == "/metrics":
            return await call_next(request)

        handler = extract_route_template(request)
        method = request.method

        HTTP_REQUESTS_IN_PROGRESS.labels(method=method, handler=handler).inc()
        start_time = time.perf_counter()
        status_code = 500
        exception_caught = False

        try:
            response: Response = await call_next(request)
            status_code = response.status_code
            return response
        except Exception as exc:
            exception_caught = True
            status_code = 500
            HTTP_ERRORS_TOTAL.labels(
                method=method,
                handler=handler,
                status=500,
                error_type=exc.__class__.__name__,
            ).inc()
            raise exc
        finally:
            duration_s = time.perf_counter() - start_time
            HTTP_REQUESTS_IN_PROGRESS.labels(method=method, handler=handler).dec()
            HTTP_REQUESTS_TOTAL.labels(
                method=method,
                handler=handler,
                status=status_code,
            ).inc()
            HTTP_REQUEST_DURATION_SECONDS.labels(
                method=method,
                handler=handler,
            ).observe(duration_s)

            if status_code >= 400 and not exception_caught:
                HTTP_ERRORS_TOTAL.labels(
                    method=method,
                    handler=handler,
                    status=status_code,
                    error_type=f"HTTP_{status_code}",
                ).inc()
