"""
Unit and Integration Tests for Phase 6: Native Infrastructure, Structured Logging & Prometheus Metrics.
"""

import json
import logging
import uuid
import pytest
from unittest.mock import patch
from fastapi.testclient import TestClient

from backend.app.core.config import settings
from backend.app.core.logging import StructuredJsonFormatter, sanitize_url, sanitize_log_dict, get_correlation_id
from backend.app.core.metrics import (
    metrics_registry,
    HTTP_REQUESTS_TOTAL,
    ML_INFERENCE_REQUESTS_TOTAL,
    extract_route_template,
)
from backend.app.cli.migrate import get_alembic_config, run_check, check_preflight_database


# ---------------------------------------------------------------------------
# Structured Logging Tests
# ---------------------------------------------------------------------------

def test_structured_json_formatter():
    formatter = StructuredJsonFormatter()
    record = logging.LogRecord(
        name="test_logger",
        level=logging.INFO,
        pathname=__file__,
        lineno=42,
        msg="Test event message",
        args=(),
        exc_info=None,
    )
    record.correlation_id = "test-corr-id-123"
    record.request_method = "GET"
    record.request_path = "/api/v1/health"
    record.status_code = 200

    output = formatter.format(record)
    data = json.loads(output)

    assert data["level"] == "INFO"
    assert data["logger"] == "test_logger"
    assert data["event"] == "Test event message"
    assert data["correlation_id"] == "test-corr-id-123"
    assert data["http"]["method"] == "GET"
    assert data["http"]["path"] == "/api/v1/health"
    assert data["http"]["status_code"] == 200
    assert "timestamp" in data


def test_sanitize_helpers():
    # URL sanitization
    sensitive_url = "https://example.com/api?token=secret123&password=pass456&name=john"
    sanitized = sanitize_url(sensitive_url)
    assert "token=%5BREDACTED%5D" in sanitized or "token=[REDACTED]" in sanitized
    assert "password=%5BREDACTED%5D" in sanitized or "password=[REDACTED]" in sanitized
    assert "name=john" in sanitized

    # Dict sanitization
    data = {
        "user": "athlete1",
        "password": "supersecretpassword",
        "access_token": "jwt.token.here",
        "nested": {"authorization": "Bearer secret", "safe": 123},
    }
    cleaned = sanitize_log_dict(data)
    assert cleaned["password"] == "[REDACTED]"
    assert cleaned["access_token"] == "[REDACTED]"
    assert cleaned["nested"]["authorization"] == "[REDACTED]"
    assert cleaned["nested"]["safe"] == 123


# ---------------------------------------------------------------------------
# Request Correlation & Middleware Tests
# ---------------------------------------------------------------------------

def test_correlation_id_generation(client: TestClient):
    response = client.get("/api/v1/health/live")
    assert response.status_code == 200
    corr_id = response.headers.get("X-Correlation-ID")
    assert corr_id is not None
    assert len(corr_id) >= 16
    assert "X-Process-Time" in response.headers


def test_correlation_id_propagation(client: TestClient):
    custom_id = "custom-test-trace-999"
    response = client.get("/api/v1/health/live", headers={"X-Correlation-ID": custom_id})
    assert response.status_code == 200
    assert response.headers.get("X-Correlation-ID") == custom_id


def test_invalid_correlation_id_sanitized(client: TestClient):
    # Invalid characters in correlation ID should result in a generated UUID hex
    bad_id = "<script>alert(1)</script>; DROP TABLE users;--"
    response = client.get("/api/v1/health/live", headers={"X-Correlation-ID": bad_id})
    assert response.status_code == 200
    corr_id = response.headers.get("X-Correlation-ID")
    assert corr_id != bad_id
    assert len(corr_id) == 32  # uuid4().hex is 32 chars


# ---------------------------------------------------------------------------
# Prometheus Metrics & Access Control Tests
# ---------------------------------------------------------------------------

def test_metrics_endpoint_accessible(client: TestClient):
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "text/plain" in response.headers.get("content-type", "")
    content = response.text
    assert "http_requests_total" in content
    assert "http_request_duration_seconds" in content
    assert "ml_inference_requests_total" in content


def test_metrics_disabled_returns_404(client: TestClient):
    with patch.object(settings, "METRICS_ENABLED", False):
        response = client.get("/metrics")
        assert response.status_code == 404
        assert "disabled" in response.json()["detail"].lower()


def test_metrics_token_auth_enforcement(client: TestClient):
    with patch.object(settings, "METRICS_HTTP_AUTH_TOKEN", "secure_metrics_token_xyz"):
        # Without token
        res_no_token = client.get("/metrics")
        assert res_no_token.status_code == 401
        assert "token" in res_no_token.json()["detail"].lower() or "auth" in res_no_token.json()["detail"].lower()

        # With wrong token
        res_bad_token = client.get("/metrics", headers={"Authorization": "Bearer wrong_token"})
        assert res_bad_token.status_code == 401

        # With correct Bearer token
        res_bearer = client.get("/metrics", headers={"Authorization": "Bearer secure_metrics_token_xyz"})
        assert res_bearer.status_code == 200
        assert "http_requests_total" in res_bearer.text

        # With correct X-Metrics-Token header
        res_header = client.get("/metrics", headers={"X-Metrics-Token": "secure_metrics_token_xyz"})
        assert res_header.status_code == 200


def test_metrics_ip_restriction(client: TestClient):
    with patch.object(settings, "METRICS_ALLOWED_IPS", ["192.168.1.50"]):
        # TestClient uses testclient as host by default
        response = client.get("/metrics")
        assert response.status_code == 403
        assert "restricted" in response.json()["detail"].lower()


def test_route_template_extraction():
    from unittest.mock import MagicMock
    mock_request = MagicMock()
    mock_route = MagicMock()
    mock_route.path = "/api/v1/ai/insights/{athlete_id}"
    mock_request.scope = {"route": mock_route}
    mock_request.url.path = f"/api/v1/ai/insights/{uuid.uuid4()}"

    template = extract_route_template(mock_request)
    assert template == "/api/v1/ai/insights/{athlete_id}"


# ---------------------------------------------------------------------------
# Health & Readiness Probes Tests
# ---------------------------------------------------------------------------

def test_liveness_and_readiness(client: TestClient):
    res_live = client.get("/api/v1/health/live")
    assert res_live.status_code == 200
    assert res_live.json()["status"] == "online"

    res_ready = client.get("/api/v1/health/ready")
    assert res_ready.status_code == 200
    assert res_ready.json()["ready"] is True
    assert res_ready.json()["database"]["connected"] is True


def test_readiness_failure_returns_503(client: TestClient):
    with patch("backend.app.api.v1.endpoints.health.check_db_health", return_value={"connected": False, "status": "unhealthy"}):
        response = client.get("/api/v1/health/ready")
        assert response.status_code == 503
        assert response.json()["ready"] is False


# ---------------------------------------------------------------------------
# Database Migration CLI Tests
# ---------------------------------------------------------------------------

def test_preflight_db_check():
    assert check_preflight_database() is True


def test_migration_check_up_to_date():
    cfg = get_alembic_config()
    exit_code = run_check(cfg)
    assert exit_code == 0
