"""
API tests for Authentication endpoints (Registration, Login, Refresh, Logout, Me).
"""

import uuid
from fastapi.testclient import TestClient


def test_user_registration_success(client: TestClient):
    unique_email = f"athlete_{uuid.uuid4().hex[:8]}@test.com"
    payload = {
        "email": unique_email,
        "password": "StrongPassword123!",
        "full_name": "Test Athlete",
        "role": "athlete"
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == unique_email.lower()
    assert data["full_name"] == "Test Athlete"
    assert "athlete" in data["roles"]
    assert "id" in data


def test_user_registration_duplicate_email(client: TestClient):
    unique_email = f"duplicate_{uuid.uuid4().hex[:8]}@test.com"
    payload = {
        "email": unique_email,
        "password": "StrongPassword123!",
        "full_name": "Initial Athlete",
        "role": "athlete"
    }
    # First registration
    res1 = client.post("/api/v1/auth/register", json=payload)
    assert res1.status_code == 201

    # Second registration with same email
    res2 = client.post("/api/v1/auth/register", json=payload)
    assert res2.status_code == 409
    data = res2.json()
    assert data["success"] is False
    assert "already exists" in data["error"]["message"]


def test_user_registration_invalid_password_length(client: TestClient):
    payload = {
        "email": "short_pwd@test.com",
        "password": "short",  # Less than 8 characters
        "full_name": "Short Pwd",
        "role": "athlete"
    }
    response = client.post("/api/v1/auth/register", json=payload)
    assert response.status_code == 422


def test_user_login_success(client: TestClient):
    email = f"login_{uuid.uuid4().hex[:8]}@test.com"
    password = "CorrectPassword123!"

    # Register user first
    reg_res = client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Login User",
        "role": "athlete"
    })
    assert reg_res.status_code == 201

    # Login
    login_res = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": password
    })
    assert login_res.status_code == 200
    data = login_res.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] > 0


def test_user_login_invalid_credentials(client: TestClient):
    response = client.post("/api/v1/auth/login", json={
        "email": "nonexistent@test.com",
        "password": "SomePassword123!"
    })
    assert response.status_code == 401
    data = response.json()
    assert data["success"] is False
    assert data["error"]["code"] == "UNAUTHORIZED"


def test_get_current_user_me(client: TestClient):
    email = f"me_{uuid.uuid4().hex[:8]}@test.com"
    password = "Password12345!"

    # Register
    client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Profile Checker",
        "role": "recruiter"
    })

    # Login
    login_res = client.post("/api/v1/auth/login", json={
        "email": email,
        "password": password
    })
    token = login_res.json()["access_token"]

    # Call /me with token
    headers = {"Authorization": f"Bearer {token}"}
    me_res = client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    data = me_res.json()
    assert data["email"] == email.lower()
    assert "recruiter" in data["roles"]


def test_get_current_user_unauthorized(client: TestClient):
    # Call /me without token
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_token_refresh_and_rotation(client: TestClient):
    email = f"refresh_{uuid.uuid4().hex[:8]}@test.com"
    password = "Password12345!"

    client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Token Rotator",
        "role": "athlete"
    })

    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    first_refresh = login_res.json()["refresh_token"]

    # First refresh
    refresh_res = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert refresh_res.status_code == 200
    second_refresh = refresh_res.json()["refresh_token"]
    assert second_refresh != first_refresh

    # Attempt to reuse old rotated refresh token (must be rejected)
    reuse_res = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert reuse_res.status_code == 401


def test_user_logout(client: TestClient):
    email = f"logout_{uuid.uuid4().hex[:8]}@test.com"
    password = "Password12345!"

    client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Logout User",
        "role": "athlete"
    })

    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    refresh_token = login_res.json()["refresh_token"]

    # Logout
    logout_res = client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})
    assert logout_res.status_code == 200

    # Attempt to refresh with revoked token
    refresh_res = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert refresh_res.status_code == 401
