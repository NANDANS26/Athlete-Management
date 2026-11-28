"""
Athlete Management Platform - Phase 7 Wearable Integrations & Telemetry Tests
Tests provider registration, OAuth state lifecycle, token encryption,
mobile bridges, sync idempotency, data quality plausibility rejection,
and ACWR workload analytics with non-diagnostic disclaimers.
"""

import uuid
from datetime import datetime, timezone, timedelta
from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.core.security import hash_password, create_access_token
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.integrations import OAuthState, WearableActivity, WearableSyncLog
from backend.app.database.models.analytics import DataQualityRejection
from backend.app.integrations.crypto import encrypt_token, decrypt_token
from backend.app.integrations.sync import SyncEngine
from backend.app.integrations.base import RawActivityData


def _create_athlete(db: Session, client: TestClient, email: str = "phase7.athlete@antigravity.internal"):
    role = db.query(Role).filter(Role.name == "athlete").first()
    if not role:
        role = Role(name="athlete", description="Athlete role")
        db.add(role)
        db.flush()

    user = User(
        email=email,
        password_hash=hash_password("Phase7SecurePass!"),
        full_name="Elena Rostova",
        is_active=True,
    )
    db.add(user)
    db.flush()

    ur = UserRole(user_id=user.id, role_id=role.id)
    db.add(ur)

    profile = AthleteProfile(
        user_id=user.id,
        sport="Track and Field",
        position="Sprinter",
        height_cm=175.0,
        weight_kg=65.0,
    )
    db.add(profile)
    db.commit()

    token = create_access_token(subject=str(user.id), roles=["athlete"])
    client.headers = {"Authorization": f"Bearer {token}"}
    return user, profile


def test_token_encryption_and_decryption():
    """Verify Fernet authenticated encryption roundtrips correctly."""
    raw_secret = "strava_access_token_super_secret_xyz123"
    encrypted = encrypt_token(raw_secret)
    assert encrypted != raw_secret
    assert isinstance(encrypted, str)

    decrypted = decrypt_token(encrypted)
    assert decrypted == raw_secret
    assert decrypt_token(None) is None


def test_get_providers_metadata(db_session: Session, client: TestClient):
    """Verify listing of all supported wearable provider architectures."""
    _create_athlete(db_session, client)
    response = client.get("/api/v1/integrations/providers")
    assert response.status_code == 200
    providers = response.json()
    assert len(providers) >= 4

    p_ids = [p["id"] for p in providers]
    assert "strava" in p_ids
    assert "google_health" in p_ids
    assert "health_connect" in p_ids
    assert "healthkit" in p_ids


def test_get_connections_empty(db_session: Session, client: TestClient):
    """Verify clean initial state has no active wearable connections."""
    _create_athlete(db_session, client)
    response = client.get("/api/v1/integrations/connections")
    assert response.status_code == 200
    assert response.json() == []


def test_oauth_connect_unconfigured_provider(db_session: Session, client: TestClient):
    """When credentials are not set on host, return 400 with truthful configuration notice."""
    _create_athlete(db_session, client)
    with patch.object(settings, "STRAVA_CLIENT_ID", None), patch.object(settings, "STRAVA_CLIENT_SECRET", None):
        response = client.post("/api/v1/integrations/strava/connect")
        assert response.status_code == 400
        data = response.json()
        error_msg = data.get("error", {}).get("message") or data.get("detail", "")
        assert "not configured" in error_msg.lower()


def test_oauth_connect_configured_generates_state(db_session: Session, client: TestClient):
    """When credentials exist, authorization URL is returned and state record is created."""
    user, profile = _create_athlete(db_session, client)
    with patch.object(settings, "STRAVA_CLIENT_ID", "mock_strava_client_id"), patch.object(settings, "STRAVA_CLIENT_SECRET", "mock_strava_client_secret"):
        response = client.post("/api/v1/integrations/strava/connect")
        assert response.status_code == 200
        data = response.json()
        assert "authorization_url" in data
        assert "state" in data
        assert "strava.com/oauth/authorize" in data["authorization_url"]

        state_rec = db_session.query(OAuthState).filter(OAuthState.state == data["state"]).first()
        assert state_rec is not None
        assert state_rec.athlete_id == profile.id
        assert state_rec.provider == "strava"
        assert state_rec.used is False


def test_oauth_callback_invalid_state(db_session: Session, client: TestClient):
    """Calling callback with non-existent state must be rejected with 403."""
    _create_athlete(db_session, client)
    response = client.get("/api/v1/integrations/strava/callback?code=mock_code&state=non_existent_state")
    assert response.status_code == 403
    data = response.json()
    error_msg = data.get("error", {}).get("message") or data.get("detail", "")
    assert "unrecognized" in error_msg.lower() or "invalid" in error_msg.lower()


def test_oauth_callback_expired_state(db_session: Session, client: TestClient):
    """State older than expiry must be rejected with 403."""
    user, profile = _create_athlete(db_session, client)
    expired_state = OAuthState(
        athlete_id=profile.id,
        provider="strava",
        state=f"expired_{uuid.uuid4().hex}",
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
        used=False,
    )
    db_session.add(expired_state)
    db_session.commit()

    response = client.get(f"/api/v1/integrations/strava/callback?code=mock_code&state={expired_state.state}")
    assert response.status_code == 403
    data = response.json()
    error_msg = data.get("error", {}).get("message") or data.get("detail", "")
    assert "expired" in error_msg.lower()


def test_oauth_callback_idor_prevention(db_session: Session, client: TestClient):
    """User B cannot complete callback using state generated for User A."""
    _, profile_a = _create_athlete(db_session, client, email="user.a@antigravity.internal")

    state_obj = OAuthState(
        athlete_id=profile_a.id,
        provider="strava",
        state=f"user_a_state_{uuid.uuid4().hex}",
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        used=False,
    )
    db_session.add(state_obj)
    db_session.commit()

    # Now login as User B
    _create_athlete(db_session, client, email="user.b@antigravity.internal")
    response = client.get(f"/api/v1/integrations/strava/callback?code=mock_code&state={state_obj.state}")
    assert response.status_code == 403
    data = response.json()
    error_msg = data.get("error", {}).get("message") or data.get("detail", "")
    assert "does not belong" in error_msg.lower() or "mismatch" in error_msg.lower()


def test_strava_webhook_verification(db_session: Session, client: TestClient):
    """Strava subscription challenge responds with the hub.challenge echo."""
    with patch.object(settings, "STRAVA_WEBHOOK_VERIFY_TOKEN", "test_webhook_secret"):
        response = client.get(
            "/api/v1/integrations/strava/webhook?hub.mode=subscribe&hub.challenge=test_challenge_123&hub.verify_token=test_webhook_secret"
        )
        assert response.status_code == 200
        assert response.json() == {"hub.challenge": "test_challenge_123"}


def test_strava_webhook_invalid_token(db_session: Session, client: TestClient):
    """Strava subscription with mismatched token returns 403."""
    with patch.object(settings, "STRAVA_WEBHOOK_VERIFY_TOKEN", "test_webhook_secret"):
        response = client.get(
            "/api/v1/integrations/strava/webhook?hub.mode=subscribe&hub.challenge=test_challenge_123&hub.verify_token=wrong_secret"
        )
        assert response.status_code == 403


def test_health_connect_mobile_bridge_ingest(db_session: Session, client: TestClient):
    """Verify ingestion of activities and sleep from Android Health Connect bridge."""
    user, profile = _create_athlete(db_session, client)
    now = datetime.now(timezone.utc)
    payload = {
        "device_manufacturer": "Google",
        "device_model": "Pixel 8",
        "daily_steps": 8500,
        "resting_heart_rate": 56,
        "activities": [
            {
                "record_id": "hc-act-001",
                "exercise_type": "Running",
                "title": "Track Intervals",
                "start_time": (now - timedelta(hours=1)).isoformat(),
                "end_time": now.isoformat(),
                "duration_seconds": 3600,
                "distance_meters": 10000.0,
            }
        ],
        "sleep_sessions": [
            {
                "session_id": "hc-sleep-001",
                "start_time": (now - timedelta(hours=9)).isoformat(),
                "end_time": (now - timedelta(hours=1)).isoformat(),
                "duration_hours": 8.0,
                "sleep_score": 88.0,
            }
        ]
    }

    response = client.post("/api/v1/integrations/health-connect/ingest", json=payload)
    assert response.status_code == 201
    res_data = response.json()
    assert res_data["status"] == "success"
    assert res_data["provider"] == "health_connect"
    assert res_data["activities_inserted"] >= 1

    # Check sync log was recorded
    log = db_session.query(WearableSyncLog).filter(WearableSyncLog.athlete_id == profile.id).first()
    assert log is not None
    assert log.records_inserted >= 1


def test_healthkit_mobile_bridge_ingest(db_session: Session, client: TestClient):
    """Verify ingestion of workouts from Apple HealthKit bridge."""
    user, profile = _create_athlete(db_session, client)
    now = datetime.now(timezone.utc)
    payload = {
        "app_version": "1.0.0",
        "device_model": "iPhone 15 Pro",
        "workouts": [
            {
                "uuid": "hk-workout-001",
                "workout_activity_type": "HKWorkoutActivityTypeRunning",
                "duration_seconds": 2700,
                "total_distance_meters": 8000.0,
                "total_energy_burned_kcal": 620.0,
                "start_date": (now - timedelta(minutes=45)).isoformat(),
                "end_date": now.isoformat(),
            }
        ]
    }

    response = client.post("/api/v1/integrations/healthkit/ingest", json=payload)
    assert response.status_code == 201
    assert response.json()["status"] == "success"
    assert response.json()["workouts_inserted"] == 1


def test_sync_engine_idempotency_and_update(db_session: Session, client: TestClient):
    """Verify SyncEngine updates existing record rather than duplicating on repeated sync."""
    user, profile = _create_athlete(db_session, client)

    activity1 = RawActivityData(
        provider_activity_id="strava_act_99999",
        activity_name="Morning 10k Run",
        sport_type="Run",
        start_time=datetime.now(timezone.utc) - timedelta(days=1),
        duration_seconds=3600,
        distance_meters=10000.0,
        avg_heart_rate=155,
        max_heart_rate=175,
    )

    # First ingestion
    ins1, upd1, rej1 = SyncEngine.process_and_store_activities(
        db=db_session,
        athlete_id=profile.id,
        provider="strava",
        activities=[activity1],
    )
    assert ins1 == 1
    assert upd1 == 0
    assert rej1 == 0

    # Second ingestion with updated name & distance
    activity1_updated = RawActivityData(
        provider_activity_id="strava_act_99999",
        activity_name="Morning 10k Run - Calibrated",
        sport_type="Run",
        start_time=datetime.now(timezone.utc) - timedelta(days=1),
        duration_seconds=3600,
        distance_meters=10050.0,
        avg_heart_rate=156,
        max_heart_rate=175,
    )

    ins2, upd2, rej2 = SyncEngine.process_and_store_activities(
        db=db_session,
        athlete_id=profile.id,
        provider="strava",
        activities=[activity1_updated],
    )
    assert ins2 == 0
    assert upd2 == 1
    assert rej2 == 0

    # Ensure total rows is 1
    total = db_session.query(WearableActivity).filter(
        WearableActivity.athlete_id == profile.id,
        WearableActivity.provider_activity_id == "strava_act_99999"
    ).count()
    assert total == 1


def test_physical_plausibility_filter_rejection(db_session: Session, client: TestClient):
    """Verify physiologically implausible data is rejected and logged to data_quality_rejections."""
    user, profile = _create_athlete(db_session, client)

    implausible_activity = RawActivityData(
        provider_activity_id="glitched_gps_act_001",
        activity_name="Glitched Run",
        sport_type="Run",
        start_time=datetime.now(timezone.utc),
        duration_seconds=95000,  # > 24 hours
        avg_heart_rate=260,       # > 250 bpm
    )

    ins, upd, rej = SyncEngine.process_and_store_activities(
        db=db_session,
        athlete_id=profile.id,
        provider="strava",
        activities=[implausible_activity],
    )

    assert ins == 0
    assert upd == 0
    assert rej == 1

    # Check rejection was logged
    rejection = db_session.query(DataQualityRejection).filter(
        DataQualityRejection.athlete_id == profile.id
    ).first()
    assert rejection is not None
    assert "exceeds" in rejection.reason.lower() or "bounds" in rejection.reason.lower()


def test_acwr_workload_calculation_and_disclaimer(db_session: Session, client: TestClient):
    """Verify ACWR calculation endpoint returns non-diagnostic disclaimer and load metrics."""
    user, profile = _create_athlete(db_session, client)

    # Initially insufficient data
    resp_empty = client.get("/api/v1/integrations/workload/acwr")
    assert resp_empty.status_code == 200
    data_empty = resp_empty.json()
    assert data_empty["status"] == "insufficient_data"
    assert "disclaimer" in data_empty
    assert "not a clinical diagnostic tool" in data_empty["disclaimer"].lower()

    # Populate 14 days of activities
    now = datetime.now(timezone.utc)
    for d in range(14):
        act = WearableActivity(
            athlete_id=profile.id,
            provider="strava",
            provider_activity_id=f"act_day_{d}",
            activity_name=f"Daily Run {d}",
            sport_type="Run",
            start_time=now - timedelta(days=d, hours=2),
            duration_seconds=3600,
            distance_meters=10000.0,
            avg_heart_rate=150,
            training_load=75.0,
            data_quality="valid",
        )
        db_session.add(act)
    db_session.commit()

    resp_calc = client.get("/api/v1/integrations/workload/acwr")
    assert resp_calc.status_code == 200
    data_calc = resp_calc.json()
    assert data_calc["status"] == "calculated"
    assert data_calc["acute_load_7d"] > 0
    assert data_calc["chronic_load_28d_weekly_avg"] > 0
    assert data_calc["acwr"] > 0
    assert data_calc["risk_band"] in ["optimal", "elevated", "high_spike", "low_deload"]
    assert "disclaimer" in data_calc
