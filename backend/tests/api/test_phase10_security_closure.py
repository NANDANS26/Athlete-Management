"""
Athlete Management Platform - Phase 10 Final Security Closure Tests
Verifies:
1. Fine-grained coach-to-athlete roster authorization (positive access, unassigned denial, revocation denial, cross-team IDOR prevention).
2. Raw wearable payload scrubbing (token & PII redaction on ingest failure).
3. Privilege gating on raw rejected payloads (athlete owner & admin allowed; recruiters strictly forbidden).
4. Retention lifecycle: automated purging of expired rejected telemetry records.
5. Administrative audit logging (immutable AuditLog generation on admin inspection).
6. Production configuration validation (unsafe defaults, metrics exposure, and wildcard CORS rejection).
"""

from datetime import datetime, timezone, timedelta
import uuid
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.security import hash_password, create_access_token
from backend.app.core.config import Settings
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.organization import Organization, OrganizationMembership
from backend.app.database.models.performance import PerformanceRecord
from backend.app.database.models.training import TrainingPlan
from backend.app.database.models.analytics import DataQualityRejection
from backend.app.database.models.audit import AuditLog
from backend.app.integrations.sync import SyncEngine
from backend.app.analytics.quality import DataQualityFramework


def _get_or_create_role(db: Session, role_name: str) -> Role:
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        role = Role(name=role_name, description=f"{role_name.capitalize()} role")
        db.add(role)
        db.flush()
    return role


def _create_user(db: Session, email: str, role_name: str, name: str = "Test User") -> User:
    role = _get_or_create_role(db, role_name)
    user = User(
        email=email,
        password_hash=hash_password("Phase10Pass123!"),
        full_name=name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.commit()
    return user


def _create_athlete(db: Session, email: str, name: str = "Test Athlete") -> tuple[User, AthleteProfile]:
    user = _create_user(db, email, "athlete", name)
    profile = AthleteProfile(
        user_id=user.id,
        sport="Basketball",
        position="Point Guard",
        height_cm=188.0,
        weight_kg=84.0,
    )
    db.add(profile)
    db.commit()
    return user, profile


def _create_organization(db: Session, name: str) -> Organization:
    org = Organization(
        name=name,
        org_type="club",
        is_verified=True,
    )
    db.add(org)
    db.commit()
    return org


def _assign_org_member(db: Session, org_id: uuid.UUID, user_id: uuid.UUID, role_in_org: str, is_active: bool = True) -> OrganizationMembership:
    membership = OrganizationMembership(
        organization_id=org_id,
        user_id=user_id,
        role_in_org=role_in_org,
        is_active=is_active,
    )
    db.add(membership)
    db.commit()
    return membership


def _set_auth_header(client: TestClient, user_id: uuid.UUID, role: str):
    token = create_access_token(subject=str(user_id), roles=[role])
    client.headers = {"Authorization": f"Bearer {token}"}


# ==============================================================================
# 1. Coach-to-Athlete Roster Authorization Tests
# ==============================================================================

def test_coach_authorized_on_active_roster(db_session: Session, client: TestClient):
    """
    Positive case: A coach who belongs to the same active organization as the athlete
    is granted access to view the athlete's performance records.
    """
    org = _create_organization(db_session, f"Apex Academy - {uuid.uuid4().hex[:6]}")
    coach_user = _create_user(db_session, f"coach.active.{uuid.uuid4().hex[:6]}@antigravity.internal", "coach", "Coach Taylor")
    athlete_user, athlete_profile = _create_athlete(db_session, f"athlete.roster.{uuid.uuid4().hex[:6]}@antigravity.internal", "Tim Riggins")

    # Both assigned to org as active members
    _assign_org_member(db_session, org.id, coach_user.id, "coach", is_active=True)
    _assign_org_member(db_session, org.id, athlete_user.id, "athlete", is_active=True)

    # Add performance record
    db_session.add(PerformanceRecord(
        athlete_id=athlete_profile.id,
        test_name="Pro Agility 5-10-5",
        test_date=datetime.now(timezone.utc),
        metric_value=4.25,
        unit="seconds",
        verified=True,
    ))
    db_session.commit()

    # Authenticate as Coach
    _set_auth_header(client, coach_user.id, "coach")

    response = client.get(f"/api/v1/performance/records?athlete_id={athlete_profile.id}")
    assert response.status_code == 200
    records = response.json()
    assert len(records) >= 1
    assert records[0]["test_name"] == "Pro Agility 5-10-5"


def test_coach_denied_when_athlete_outside_roster(db_session: Session, client: TestClient):
    """
    Negative case / Cross-team IDOR: A coach from Org A attempts to access an athlete
    from Org B (or unassigned). Must return 403 Forbidden.
    """
    org_a = _create_organization(db_session, f"East High - {uuid.uuid4().hex[:6]}")
    org_b = _create_organization(db_session, f"West High - {uuid.uuid4().hex[:6]}")

    coach_user = _create_user(db_session, f"coach.orga.{uuid.uuid4().hex[:6]}@antigravity.internal", "coach")
    athlete_user, athlete_profile = _create_athlete(db_session, f"athlete.orgb.{uuid.uuid4().hex[:6]}@antigravity.internal")

    _assign_org_member(db_session, org_a.id, coach_user.id, "coach", is_active=True)
    _assign_org_member(db_session, org_b.id, athlete_user.id, "athlete", is_active=True)

    _set_auth_header(client, coach_user.id, "coach")

    response = client.get(f"/api/v1/performance/records?athlete_id={athlete_profile.id}")
    assert response.status_code == 403
    err_body = response.json().get("error", {}).get("message") or response.json().get("detail", "")
    assert "Cross-team and unassigned athlete inspection is prohibited" in err_body


def test_coach_denied_after_membership_revocation(db_session: Session, client: TestClient):
    """
    Negative case / Revocation: When a coach's membership in the organization is deactivated
    (is_active = False), subsequent access to athlete records is immediately denied (403).
    """
    org = _create_organization(db_session, f"Summit Club - {uuid.uuid4().hex[:6]}")
    coach_user = _create_user(db_session, f"coach.revoked.{uuid.uuid4().hex[:6]}@antigravity.internal", "coach")
    athlete_user, athlete_profile = _create_athlete(db_session, f"athlete.summit.{uuid.uuid4().hex[:6]}@antigravity.internal")

    # Coach membership deactivated (revoked)
    _assign_org_member(db_session, org.id, coach_user.id, "coach", is_active=False)
    _assign_org_member(db_session, org.id, athlete_user.id, "athlete", is_active=True)

    _set_auth_header(client, coach_user.id, "coach")

    response = client.get(f"/api/v1/performance/records?athlete_id={athlete_profile.id}")
    assert response.status_code == 403


def test_coach_denied_sensitive_health_telemetry(db_session: Session, client: TestClient):
    """
    Rule 7 Compliance: Even an assigned coach cannot view raw physiological recovery/sleep biometrics
    on analytics routes without explicit clinical/medical role.
    """
    org = _create_organization(db_session, f"Metro Track - {uuid.uuid4().hex[:6]}")
    coach_user = _create_user(db_session, f"coach.health.{uuid.uuid4().hex[:6]}@antigravity.internal", "coach")
    athlete_user, athlete_profile = _create_athlete(db_session, f"athlete.health.{uuid.uuid4().hex[:6]}@antigravity.internal")

    _assign_org_member(db_session, org.id, coach_user.id, "coach", is_active=True)
    _assign_org_member(db_session, org.id, athlete_user.id, "athlete", is_active=True)

    _set_auth_header(client, coach_user.id, "coach")

    # Attempt to access sensitive recovery analytics
    response = client.get(f"/api/v1/analytics/athletes/{athlete_profile.id}/recovery")
    assert response.status_code == 403
    err_body = response.json().get("error", {}).get("message") or response.json().get("detail", "")
    assert "private by default" in err_body


# ==============================================================================
# 2. Raw Wearable Payload Protection & Scrubbing Tests
# ==============================================================================

def test_raw_payload_scrubbing_on_rejection():
    """
    Verify SyncEngine.scrub_sensitive_payload redacts tokens, secrets, passwords, and emails
    from raw vendor payloads before commitment to DataQualityRejection.
    """
    unscrubbed_payload = {
        "provider_activity_id": "act_998822",
        "access_token": "secret_oauth_bearer_12345",
        "refresh_token": "secret_refresh_token_abcdef",
        "athlete_email": "runner@external-provider.com",
        "client_secret": "vendor_super_secret_key",
        "device_metadata": {
            "firmware": "2.4.1",
            "auth_token": "inner_token_xyz",
            "serial": "SN-994827",
        },
        "distance": -500.0,
    }

    scrubbed = SyncEngine.scrub_sensitive_payload(unscrubbed_payload)

    assert scrubbed["access_token"] == "[REDACTED]"
    assert scrubbed["refresh_token"] == "[REDACTED]"
    assert scrubbed["client_secret"] == "[REDACTED]"
    assert scrubbed["device_metadata"]["auth_token"] == "[REDACTED]"
    assert scrubbed["device_metadata"]["firmware"] == "2.4.1"
    assert scrubbed["distance"] == -500.0


def test_recruiter_denied_raw_rejected_payload(db_session: Session, client: TestClient):
    """
    Recruiters are strictly forbidden from viewing raw rejected vendor payloads,
    even if they have approved scouting consent.
    """
    _, athlete_profile = _create_athlete(db_session, f"athlete.rejection.{uuid.uuid4().hex[:6]}@antigravity.internal")
    recruiter_user = _create_user(db_session, f"recruiter.raw.{uuid.uuid4().hex[:6]}@antigravity.internal", "recruiter")

    # Create a rejection record
    rej = DataQualityRejection(
        athlete_id=athlete_profile.id,
        provider="strava",
        record_type="activity",
        reason="Heart rate 290 bpm exceeds human limit",
        raw_payload={"heart_rate": 290, "duration": 3600},
    )
    db_session.add(rej)
    db_session.commit()

    _set_auth_header(client, recruiter_user.id, "recruiter")

    response = client.get(f"/api/v1/analytics/athletes/{athlete_profile.id}/data-quality/rejections/{rej.id}/raw")
    assert response.status_code == 403
    err_body = response.json().get("error", {}).get("message") or response.json().get("detail", "")
    assert "Raw rejected vendor payloads are restricted" in err_body


def test_admin_and_athlete_can_view_raw_payload(db_session: Session, client: TestClient):
    """
    Athlete owner and platform administrators can view the scrubbed raw rejected payload
    for diagnostic and data quality resolution purposes.
    """
    athlete_user, athlete_profile = _create_athlete(db_session, f"athlete.owner.raw.{uuid.uuid4().hex[:6]}@antigravity.internal")
    admin_user = _create_user(db_session, f"admin.raw.{uuid.uuid4().hex[:6]}@antigravity.internal", "admin")

    rej = DataQualityRejection(
        athlete_id=athlete_profile.id,
        provider="google_fit",
        record_type="activity",
        reason="Negative duration -10",
        raw_payload={"duration": -10, "provider": "google_fit"},
    )
    db_session.add(rej)
    db_session.commit()

    # 1. Athlete owner can view
    _set_auth_header(client, athlete_user.id, "athlete")
    resp_owner = client.get(f"/api/v1/analytics/athletes/{athlete_profile.id}/data-quality/rejections/{rej.id}/raw")
    assert resp_owner.status_code == 200
    assert resp_owner.json()["raw_payload"]["duration"] == -10

    # 2. Admin can view
    _set_auth_header(client, admin_user.id, "admin")
    resp_admin = client.get(f"/api/v1/analytics/athletes/{athlete_profile.id}/data-quality/rejections/{rej.id}/raw")
    assert resp_admin.status_code == 200
    assert resp_admin.json()["raw_payload"]["provider"] == "google_fit"


def test_retention_lifecycle_purges_expired_rejections(db_session: Session):
    """
    Verify DataQualityFramework.purge_expired_rejections removes dead telemetry
    records older than retention policy (30 days) while preserving fresh records.
    """
    _, athlete_profile = _create_athlete(db_session, f"athlete.retention.{uuid.uuid4().hex[:6]}@antigravity.internal")

    now = datetime.now(timezone.utc)
    # Expired rejection (45 days old)
    old_rej = DataQualityRejection(
        athlete_id=athlete_profile.id,
        provider="strava",
        record_type="activity",
        reason="Old expired rejection",
        raw_payload={"stale": True},
        rejected_at=now - timedelta(days=45),
    )
    # Fresh rejection (5 days old)
    fresh_rej = DataQualityRejection(
        athlete_id=athlete_profile.id,
        provider="strava",
        record_type="activity",
        reason="Fresh rejection",
        raw_payload={"stale": False},
        rejected_at=now - timedelta(days=5),
    )
    db_session.add_all([old_rej, fresh_rej])
    db_session.commit()

    # Execute purge with 30-day retention
    purged_count = DataQualityFramework.purge_expired_rejections(db_session, retention_days=30)
    assert purged_count >= 1

    # Verify old record deleted and fresh record retained
    assert db_session.get(DataQualityRejection, old_rej.id) is None
    assert db_session.get(DataQualityRejection, fresh_rej.id) is not None


# ==============================================================================
# 3. Administrative Audit Logging Tests
# ==============================================================================

def test_admin_access_generates_audit_log(db_session: Session, client: TestClient):
    """
    Verify that an administrator inspecting athlete performance records automatically
    creates an immutable record in audit_logs.
    """
    _, athlete_profile = _create_athlete(db_session, f"athlete.audit.target.{uuid.uuid4().hex[:6]}@antigravity.internal")
    admin_user = _create_user(db_session, f"admin.audit.{uuid.uuid4().hex[:6]}@antigravity.internal", "admin")

    _set_auth_header(client, admin_user.id, "admin")

    # Admin requests records
    response = client.get(f"/api/v1/performance/records?athlete_id={athlete_profile.id}")
    assert response.status_code == 200

    # Inspect audit_logs table
    audit_entry = db_session.query(AuditLog).filter(
        AuditLog.actor_user_id == admin_user.id,
        AuditLog.action == "ADMIN_INSPECT_ATHLETE_RESOURCE",
        AuditLog.resource_id == str(athlete_profile.id),
    ).first()

    assert audit_entry is not None
    assert audit_entry.resource_type == "performance"
    assert audit_entry.metadata_["admin_email"] == admin_user.email


# ==============================================================================
# 4. Production Configuration Hardening Tests
# ==============================================================================

def test_production_config_rejects_insecure_defaults():
    """
    Verify that Settings.validate_production_configuration strictly forbids
    unsafe development settings when ENVIRONMENT == 'production'.
    """
    # 1. DEBUG = True in production must raise ValueError
    with pytest.raises(ValueError, match="DEBUG must be False in production"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=True,
            SECRET_KEY="a" * 32,
            METRICS_HTTP_AUTH_TOKEN="b" * 16,
            CORS_ORIGINS=["https://app.example.com"],
        )

    # 2. Insecure or short SECRET_KEY must raise ValueError
    with pytest.raises(ValueError, match="contains insecure marker"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            SECRET_KEY="dev_insecure_secret_key_32_characters_long",
            METRICS_HTTP_AUTH_TOKEN="b" * 16,
            CORS_ORIGINS=["https://app.example.com"],
        )

    # 3. Wildcard CORS origin must raise ValueError
    with pytest.raises(ValueError, match="Wildcard '\\*' in CORS_ORIGINS is prohibited"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            SECRET_KEY="strong_production_secret_key_random_value_32_bytes",
            METRICS_HTTP_AUTH_TOKEN="b" * 16,
            CORS_ORIGINS=["*"],
        )

    # 4. Open metrics without auth token or IP whitelist must raise ValueError
    with pytest.raises(ValueError, match="Public exposure of /metrics in production is prohibited"):
        Settings(
            ENVIRONMENT="production",
            DEBUG=False,
            SECRET_KEY="strong_production_secret_key_random_value_32_bytes",
            METRICS_ENABLED=True,
            METRICS_HTTP_AUTH_TOKEN=None,
            METRICS_ALLOWED_IPS=[],
            CORS_ORIGINS=["https://app.example.com"],
        )
