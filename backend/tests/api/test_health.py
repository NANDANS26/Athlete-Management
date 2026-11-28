"""
API tests for Health and Readiness probes.
"""

from fastapi.testclient import TestClient


def test_liveness_endpoint(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "online"
    assert "timestamp" in data
    assert "app" in data


def test_readiness_endpoint(client: TestClient):
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data["ready"] is True
    assert data["database"]["status"] == "healthy"
