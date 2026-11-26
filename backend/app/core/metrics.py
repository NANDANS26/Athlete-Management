"""
Athlete Management Platform - Prometheus Metrics & Observability
Provides production-grade Prometheus metrics instrumentation for HTTP traffic,
machine learning inference, and database connection pooling with low-cardinality labels.
"""

from typing import Optional, Tuple
from prometheus_client import (
    CollectorRegistry,
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
    REGISTRY,
)
from starlette.requests import Request
from starlette.responses import Response
from fastapi import HTTPException, status
from backend.app.core.config import settings

# Dedicated isolated CollectorRegistry to avoid global collision in test environments
metrics_registry = CollectorRegistry(auto_describe=True)

# ------------------------------------------------------------------------------
# 1. HTTP Request Metrics (Bounded, Low-Cardinality Labels)
# ------------------------------------------------------------------------------

HTTP_REQUESTS_TOTAL = Counter(
    "http_requests_total",
    "Total count of HTTP requests processed by endpoint and status code.",
    ["method", "handler", "status"],
    registry=metrics_registry,
)

HTTP_REQUEST_DURATION_SECONDS = Histogram(
    "http_request_duration_seconds",
    "HTTP request latency in seconds.",
    ["method", "handler"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.075, 0.1, 0.25, 0.5, 0.75, 1.0, 2.5, 5.0, 10.0],
    registry=metrics_registry,
)

HTTP_REQUESTS_IN_PROGRESS = Gauge(
    "http_requests_in_progress",
    "Current number of concurrent HTTP requests being processed.",
    ["method", "handler"],
    registry=metrics_registry,
)

HTTP_ERRORS_TOTAL = Counter(
    "http_errors_total",
    "Total count of HTTP error responses categorized by error type.",
    ["method", "handler", "status", "error_type"],
    registry=metrics_registry,
)

# ------------------------------------------------------------------------------
# 2. ML Inference Metrics
# ------------------------------------------------------------------------------

ML_INFERENCE_REQUESTS_TOTAL = Counter(
    "ml_inference_requests_total",
    "Total count of machine learning model inferences executed.",
    ["model_name", "model_version", "prediction_strategy", "status"],
    registry=metrics_registry,
)

ML_INFERENCE_DURATION_SECONDS = Histogram(
    "ml_inference_duration_seconds",
    "Inference execution time in seconds.",
    ["model_name", "model_version", "prediction_strategy"],
    buckets=[0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.0],
    registry=metrics_registry,
)

ML_INFERENCE_ERRORS_TOTAL = Counter(
    "ml_inference_errors_total",
    "Total count of machine learning inference failures.",
    ["model_name", "model_version", "error_type"],
    registry=metrics_registry,
)

# ------------------------------------------------------------------------------
# 3. Database Connection Pool Metrics
# ------------------------------------------------------------------------------

DB_POOL_SIZE = Gauge(
    "db_pool_size",
    "Configured maximum size of the PostgreSQL connection pool.",
    registry=metrics_registry,
)

DB_POOL_CHECKED_OUT = Gauge(
    "db_pool_checked_out_connections",
    "Current number of database connections actively checked out.",
    registry=metrics_registry,
)

DB_POOL_CHECKED_IN = Gauge(
    "db_pool_checked_in_connections",
    "Current number of idle database connections in the pool.",
    registry=metrics_registry,
)

DB_POOL_OVERFLOW = Gauge(
    "db_pool_overflow_connections",
    "Current number of database connections created above the pool size.",
    registry=metrics_registry,
)

DB_POOL_CHECKOUT_FAILURES_TOTAL = Counter(
    "db_pool_checkout_failures_total",
    "Total count of database connection pool checkout timeouts or failures.",
    registry=metrics_registry,
)


def update_db_pool_metrics(engine) -> None:
    """Update Prometheus Gauges reflecting live SQLAlchemy connection pool state."""
    try:
        pool = engine.pool
        DB_POOL_SIZE.set(pool.size())
        DB_POOL_CHECKED_OUT.set(pool.checkedout())
        DB_POOL_CHECKED_IN.set(pool.checkedin())
        DB_POOL_OVERFLOW.set(pool.overflow())
    except Exception:
        # Avoid failing metrics generation if DB engine is mock or unsupported
        pass


# ------------------------------------------------------------------------------
# 4. Route Template Normalization (Prevents High Cardinality IDs in Labels)
# ------------------------------------------------------------------------------

def extract_route_template(request: Request) -> str:
    """
    Extract the route template path (e.g. '/api/v1/ai/insights/{athlete_id}')
    rather than raw URL paths with unique UUIDs to maintain strictly bounded cardinality.
    """
    # 1. Fast check if Starlette scope already carries matched route
    if isinstance(request.scope, dict):
        route = request.scope.get("route")
        if route is not None and hasattr(route, "path"):
            return route.path

    # 2. Iterate app routes if available
    if hasattr(request, "app") and hasattr(request.app, "routes"):
        for route in request.app.routes:
            if hasattr(route, "matches"):
                match, _ = route.matches(request.scope)
                if match.name == "FULL":
                    return getattr(route, "path", request.url.path)

    return request.url.path


# ------------------------------------------------------------------------------
# 5. Metrics Access Control & Handler
# ------------------------------------------------------------------------------

def verify_metrics_access(request: Request) -> None:
    """
    Verify caller authorization for the /metrics endpoint.
    Enforces:
    1. Feature enablement check (METRICS_ENABLED).
    2. IP address restriction (METRICS_ALLOWED_IPS).
    3. Bearer token / header authentication (METRICS_HTTP_AUTH_TOKEN).
    """
    if not settings.METRICS_ENABLED:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Metrics endpoint is disabled.",
        )

    # 1. IP Whitelist check if configured
    allowed_ips = settings.METRICS_ALLOWED_IPS
    if allowed_ips and len(allowed_ips) > 0:
        client_ip = request.client.host if request.client else ""
        # Handle localhost synonyms
        resolved_client = "127.0.0.1" if client_ip in ("::1", "localhost") else client_ip
        normalized_allowed = [
            "127.0.0.1" if ip in ("::1", "localhost") else ip for ip in allowed_ips
        ]
        if resolved_client not in normalized_allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access to metrics endpoint is restricted from this source IP.",
            )

    # 2. Token authentication check if configured
    required_token = settings.METRICS_HTTP_AUTH_TOKEN
    if required_token:
        auth_header = request.headers.get("Authorization", "")
        token_header = request.headers.get("X-Metrics-Token", "")

        bearer_token = ""
        if auth_header.startswith("Bearer "):
            bearer_token = auth_header[7:].strip()

        token = token_header or bearer_token
        if not token or token != required_token:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unauthorized: valid metrics authentication token required.",
                headers={"WWW-Authenticate": "Bearer"},
            )


def handle_metrics_request(request: Request, db_engine=None) -> Response:
    """
    HTTP handler generating Prometheus metrics exposition format.
    """
    verify_metrics_access(request)

    if db_engine:
        update_db_pool_metrics(db_engine)

    body = generate_latest(metrics_registry)
    return Response(content=body, media_type=CONTENT_TYPE_LATEST)
