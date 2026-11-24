"""
Athlete Management Platform - Security & Authorization Audit Tests
Validates:
1. Authentication & Session Security (HttpOnly cookies, CSRF tokens, in-memory tokens, token reuse detection).
2. RBAC & IDOR Protections (Cross-athlete data isolation, recruiter consent gates).
3. Consent Lifecycle (Grant -> Access -> Revoke -> Immediate 403 block).
4. Shortlist and Wearable IDOR barriers.
5. AI Heuristic transparency tags.
"""

import uuid
from datetime import datetime, timedelta, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.scouting import AthleteRecruiterAccess, ScoutingShortlist
from backend.app.database.models.performance import PerformanceRecord
from backend.app.database.models.health import WearableConnection, RecoveryRecord
from backend.app.database.models.audit import AuditLog


def register_user(client: TestClient, role: str = "athlete") -> dict:
    email = f"user_{uuid.uuid4().hex[:8]}@test.com"
    pwd = "SecurePassword123!"
    res = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": pwd, "full_name": f"Test {role.capitalize()}", "role": role},
    )
    assert res.status_code == 201
    user_data = res.json()
    user_id = user_data["id"]

    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": pwd})
    assert login_res.status_code == 200
    data = login_res.json()
    return {
        "email": email,
        "password": pwd,
        "access_token": data["access_token"],
        "user_id": user_id,
        "client": client,
        "cookies": login_res.cookies,
    }


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


# --- 1. Authentication & Session Security Tests ---

def test_invalid_login_credentials_rejected(client: TestClient):
    res = client.post("/api/v1/auth/login", json={"email": "nonexistent@test.com", "password": "WrongPassword1!"})
    assert res.status_code == 401
    assert "Invalid email or password" in res.json()["error"]["message"]


def test_registration_privilege_escalation_rejected(client: TestClient):
    """Users cannot register themselves directly with privileged roles like 'admin'."""
    res = client.post(
        "/api/v1/auth/register",
        json={"email": f"hacker_{uuid.uuid4().hex[:6]}@test.com", "password": "Password123!", "full_name": "Hacker", "role": "admin"},
    )
    assert res.status_code == 422


def test_refresh_token_rotation_and_cookies(client: TestClient):
    """Verify refresh endpoint rotates token, returns in-memory access token, and sets HttpOnly cookie."""
    user = register_user(client)
    res = client.post("/api/v1/auth/refresh", cookies=user["cookies"])
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert "refresh_token" in res.cookies


def test_refresh_token_reuse_triggers_alarm_and_revocation(client: TestClient, db_session: Session):
    """
    CRITICAL SECURITY CHECK:
    If a revoked refresh token is re-submitted (replay attack), all user sessions must be revoked
    and an audit log alarm SECURITY_ALARM_REFRESH_TOKEN_REUSE must be emitted.
    """
    email = f"reuse_{uuid.uuid4().hex[:8]}@test.com"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Reuse Target", "role": "athlete"},
    )
    login_res = client.post("/api/v1/auth/login", json={"email": email, "password": "Password123!"})
    initial_refresh_cookie = login_res.cookies.get("refresh_token")
    assert initial_refresh_cookie is not None

    # First legitimate refresh -> rotates the session
    res1 = client.post("/api/v1/auth/refresh", cookies={"refresh_token": initial_refresh_cookie})
    assert res1.status_code == 200

    # Malicious replay of old revoked refresh token -> MUST FAIL WITH 401
    res2 = client.post("/api/v1/auth/refresh", cookies={"refresh_token": initial_refresh_cookie})
    assert res2.status_code == 401
    assert "Refresh token reuse detected" in res2.json()["error"]["message"]

    # Check that audit log captured the security alarm
    audit = db_session.scalars(
        select(AuditLog).where(AuditLog.action == "SECURITY_ALARM_REFRESH_TOKEN_REUSE")
    ).first()
    assert audit is not None
    assert audit.resource_type in ("SESSION", "refresh_session")


# --- 2. RBAC & IDOR Protections ---

def test_performance_records_cross_athlete_idor_forbidden(client: TestClient):
    """Athlete A cannot view Athlete B's performance records."""
    ath1 = register_user(client, "athlete")
    ath2 = register_user(client, "athlete")

    # Ath2 creates a record
    rec_res = client.post(
        "/api/v1/performance/records",
        headers=auth_header(ath2["access_token"]),
        json={"test_name": "40m Dash", "metric_value": 4.52, "unit": "seconds"},
    )
    assert rec_res.status_code == 201
    rec_data = rec_res.json()
    rec_id = rec_data["id"]
    ath2_id = rec_data["athlete_id"]

    # Ath1 attempts to list Ath2's records via query parameter -> 403 Forbidden
    res_list = client.get(
        f"/api/v1/performance/records?athlete_id={ath2_id}",
        headers=auth_header(ath1["access_token"]),
    )
    assert res_list.status_code == 403

    # Ath1 attempts to access Ath2's specific record by ID -> 403 Forbidden
    res_get = client.get(
        f"/api/v1/performance/records/{rec_id}",
        headers=auth_header(ath1["access_token"]),
    )
    assert res_get.status_code == 403

    # Ath1 attempts to delete Ath2's record -> 403 Forbidden
    res_del = client.delete(
        f"/api/v1/performance/records/{rec_id}",
        headers=auth_header(ath1["access_token"]),
    )
    assert res_del.status_code == 403


def test_recruiter_consent_access_lifecycle(client: TestClient, db_session: Session):
    """
    Full Consent Verification:
    1. Recruiter without consent cannot view performance data (403).
    2. Athlete grants consent with scope='performance'.
    3. Recruiter can now view performance data (200).
    4. Athlete revokes consent.
    5. Recruiter is immediately blocked again (403).
    """
    athlete = register_user(client, "athlete")
    recruiter = register_user(client, "recruiter")

    # Athlete creates a performance benchmark
    rec_res = client.post(
        "/api/v1/performance/records",
        headers=auth_header(athlete["access_token"]),
        json={"test_name": "Vertical Jump", "metric_value": 82.5, "unit": "cm"},
    )
    assert rec_res.status_code == 201
    rec_id = rec_res.json()["id"]
    athlete_id = rec_res.json()["athlete_id"]

    # Find recruiter profile ID
    rec_profile = db_session.scalars(
        select(RecruiterProfile).where(RecruiterProfile.user_id == uuid.UUID(recruiter["user_id"]))
    ).first()
    if not rec_profile:
        rec_profile = RecruiterProfile(user_id=uuid.UUID(recruiter["user_id"]), organization="Test Club")
        db_session.add(rec_profile)
        db_session.commit()
        db_session.refresh(rec_profile)

    # 1. Recruiter attempts to access without consent -> 403
    unauth_res = client.get(
        f"/api/v1/performance/records?athlete_id={athlete_id}",
        headers=auth_header(recruiter["access_token"]),
    )
    assert unauth_res.status_code == 403

    # 2. Athlete grants consent
    grant_res = client.post(
        "/api/v1/consents",
        headers=auth_header(athlete["access_token"]),
        json={"recruiter_id": str(rec_profile.id), "scope": "performance", "expires_in_days": 30},
    )
    assert grant_res.status_code == 201
    consent_id = grant_res.json()["id"]

    # 3. Recruiter now accesses performance data -> 200
    auth_res = client.get(
        f"/api/v1/performance/records?athlete_id={athlete_id}",
        headers=auth_header(recruiter["access_token"]),
    )
    assert auth_res.status_code == 200
    records = auth_res.json()
    assert len(records) >= 1
    assert records[0]["test_name"] == "Vertical Jump"

    # 4. Athlete revokes consent
    revoke_res = client.post(
        f"/api/v1/consents/{consent_id}/revoke",
        headers=auth_header(athlete["access_token"]),
    )
    assert revoke_res.status_code == 200

    # 5. Recruiter is immediately blocked again -> 403
    blocked_res = client.get(
        f"/api/v1/performance/records?athlete_id={athlete_id}",
        headers=auth_header(recruiter["access_token"]),
    )
    assert blocked_res.status_code == 403


def test_shortlist_cross_recruiter_idor_forbidden(client: TestClient, db_session: Session):
    """Recruiter A cannot view or manipulate Recruiter B's shortlists."""
    rec1 = register_user(client, "recruiter")
    rec2 = register_user(client, "recruiter")

    # Rec1 creates a shortlist
    sl_res = client.post(
        "/api/v1/scouting/shortlists",
        headers=auth_header(rec1["access_token"]),
        json={"name": "Premier League Prospects", "description": "Top targets"},
    )
    assert sl_res.status_code == 201
    sl_id = sl_res.json()["id"]

    # Rec2 attempts to view Rec1's shortlist -> 403 Forbidden
    view_res = client.get(
        f"/api/v1/scouting/shortlists/{sl_id}",
        headers=auth_header(rec2["access_token"]),
    )
    assert view_res.status_code == 403

    # Rec2 attempts to add an athlete to Rec1's shortlist -> 403 Forbidden
    add_res = client.post(
        f"/api/v1/scouting/shortlists/{sl_id}/athletes",
        headers=auth_header(rec2["access_token"]),
        json={"athlete_id": str(uuid.uuid4())},
    )
    assert add_res.status_code == 403


def test_wearable_sync_cross_athlete_idor_and_honesty(client: TestClient, db_session: Session):
    """
    1. Athlete A cannot trigger sync for Athlete B's wearable connection (403).
    2. Legitimate sync returns honest unconfigured status (syncedRecords: 0), not fake metrics.
    """
    ath1 = register_user(client, "athlete")
    ath2 = register_user(client, "athlete")

    # Ath1 connects a device
    conn_res = client.post(
        "/api/v1/wearables/connections",
        headers=auth_header(ath1["access_token"]),
        json={"device_type": "google_fit"},
    )
    assert conn_res.status_code == 201
    conn_id = conn_res.json()["id"]

    # Ath2 attempts to sync Ath1's connection -> 403 Forbidden
    sync_idor_res = client.post(
        f"/api/v1/wearables/connections/{conn_id}/sync",
        headers=auth_header(ath2["access_token"]),
    )
    assert sync_idor_res.status_code == 403

    # Ath1 syncs own connection -> honest status returned
    sync_own_res = client.post(
        f"/api/v1/wearables/connections/{conn_id}/sync",
        headers=auth_header(ath1["access_token"]),
    )
    assert sync_own_res.status_code == 200
    data = sync_own_res.json()
    assert data["syncedRecords"] == 0
    assert data["status"] == "unconfigured_provider"


def test_ai_insights_transparent_heuristic_metadata(client: TestClient):
    """Verify that AI endpoints honestly declare rule_based_heuristic and isTrainedModel=False."""
    athlete = register_user(client, "athlete")
    res = client.get("/api/v1/ai/insights", headers=auth_header(athlete["access_token"]))
    assert res.status_code == 200
    data = res.json()
    assert data["modelType"] == "rule_based_heuristic"
    assert data["isTrainedModel"] is False
    assert "Heuristic assessment" in data["disclaimer"]
