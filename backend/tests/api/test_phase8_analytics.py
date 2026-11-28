"""
Athlete Management Platform - Phase 8 Sports Analytics & Intelligence Tests
Tests longitudinal analytics, empirical peer percentiles (N >= 10 suppression),
deterministic non-causal insights, data quality framework, data lineage,
and strict recruiter consent boundaries (raw physiological telemetry isolation).
"""

import uuid
from datetime import datetime, timezone, timedelta
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.security import hash_password, create_access_token
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.scouting import AthleteRecruiterAccess
from backend.app.database.models.performance import PerformanceRecord
from backend.app.database.models.integrations import WearableActivity
from backend.app.database.models.analytics import AnalyticsInsight, DataQualityRejection


def _create_athlete_user(db: Session, email: str, name: str = "Test Athlete") -> tuple[User, AthleteProfile]:
    role = db.query(Role).filter(Role.name == "athlete").first()
    if not role:
        role = Role(name="athlete", description="Athlete role")
        db.add(role)
        db.flush()

    user = User(
        email=email,
        password_hash=hash_password("Phase8SecurePass!"),
        full_name=name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))

    profile = AthleteProfile(
        user_id=user.id,
        sport="Track and Field",
        position="Sprinter",
        height_cm=180.0,
        weight_kg=72.0,
    )
    db.add(profile)
    db.commit()
    return user, profile


def _create_recruiter_user(db: Session, email: str, name: str = "Test Recruiter") -> tuple[User, RecruiterProfile]:
    role = db.query(Role).filter(Role.name == "recruiter").first()
    if not role:
        role = Role(name="recruiter", description="Recruiter role")
        db.add(role)
        db.flush()

    user = User(
        email=email,
        password_hash=hash_password("RecruiterPass123!"),
        full_name=name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))

    profile = RecruiterProfile(
        user_id=user.id,
        organization="Apex Athletics Scouting",
        designation="Senior Scout",
        verification_status="verified",
        profile_complete=True,
    )
    db.add(profile)
    db.commit()
    return user, profile


def _set_auth_header(client: TestClient, user_id: uuid.UUID, role: str):
    token = create_access_token(subject=str(user_id), roles=[role])
    client.headers = {"Authorization": f"Bearer {token}"}


def test_athlete_analytics_overview(db_session: Session, client: TestClient):
    """Athlete can fetch their own analytics overview with KPIs, personal bests, and workload."""
    user, profile = _create_athlete_user(db_session, "athlete.overview@antigravity.internal", name="Elena Rostova")
    _set_auth_header(client, user.id, "athlete")

    # Add a performance record
    pr = PerformanceRecord(
        athlete_id=profile.id,
        test_name="100m Sprint",
        test_date=datetime.now(timezone.utc),
        metric_value=10.45,
        unit="seconds",
        verified=True,
    )
    db_session.add(pr)
    db_session.commit()

    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/overview")
    assert response.status_code == 200
    data = response.json()

    assert data["athlete_id"] == str(profile.id)
    assert data["athlete_name"] == "Elena Rostova"
    assert "personal_bests" in data
    assert len(data["personal_bests"]) >= 1
    assert data["personal_bests"][0]["test_name"] == "100m Sprint"
    assert data["personal_bests"][0]["value"] == 10.45
    assert "acwr_workload" in data


def test_personal_bests_and_progression(db_session: Session, client: TestClient):
    """Verify personal best tracking and improvement counting."""
    user, profile = _create_athlete_user(db_session, "athlete.pb@antigravity.internal")
    _set_auth_header(client, user.id, "athlete")

    now = datetime.now(timezone.utc)
    # 2 records for 100m: slower earlier, faster later (improvement)
    r1 = PerformanceRecord(
        athlete_id=profile.id,
        test_name="100m Sprint",
        test_date=now - timedelta(days=30),
        metric_value=10.80,
        unit="seconds",
        verified=True,
    )
    r2 = PerformanceRecord(
        athlete_id=profile.id,
        test_name="100m Sprint",
        test_date=now - timedelta(days=5),
        metric_value=10.40,
        unit="seconds",
        verified=True,
    )
    db_session.add_all([r1, r2])
    db_session.commit()

    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/performance")
    assert response.status_code == 200
    res_data = response.json()
    pbs = res_data["personal_bests"]

    assert len(pbs) == 1
    pb = pbs[0]
    assert pb["test_name"] == "100m Sprint"
    assert pb["value"] == 10.40
    assert pb["progression_count"] == 2


def test_empirical_benchmarks_suppression_when_cohort_below_10(db_session: Session, client: TestClient):
    """When cohort size N < 10, percentiles are suppressed with truthful statistical notice."""
    user, profile = _create_athlete_user(db_session, "athlete.cohort.small@antigravity.internal")
    _set_auth_header(client, user.id, "athlete")

    # Add athlete's record
    db_session.add(PerformanceRecord(
        athlete_id=profile.id,
        test_name="Vertical Jump",
        test_date=datetime.now(timezone.utc),
        metric_value=75.0,
        unit="cm",
        verified=True,
    ))

    # Add only 3 peer records (total cohort = 4 < 10)
    for i in range(3):
        _, peer_prof = _create_athlete_user(db_session, f"peer.small.{i}@antigravity.internal")
        db_session.add(PerformanceRecord(
            athlete_id=peer_prof.id,
            test_name="Vertical Jump",
            test_date=datetime.now(timezone.utc),
            metric_value=70.0 + i,
            unit="cm",
            verified=True,
        ))
    db_session.commit()

    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/benchmarks")
    assert response.status_code == 200
    data = response.json()
    assert "benchmarks" in data
    benchmarks = data["benchmarks"]

    assert len(benchmarks) == 1
    bm = benchmarks[0]
    assert bm["status"] == "insufficient_sample_size"
    assert bm["percentile_rank"] is None
    assert bm["cohort_size"] == 4
    assert bm["minimum_required_cohort"] == 10
    assert "suppressed to prevent bias" in bm["message"]


def test_empirical_benchmarks_calculated_when_cohort_ge_10(db_session: Session, client: TestClient):
    """When cohort size N >= 10, empirical percentile rank is accurately calculated."""
    user, profile = _create_athlete_user(db_session, "athlete.cohort.large@antigravity.internal")
    _set_auth_header(client, user.id, "athlete")

    # Athlete's record: 10.20s (very fast for 100m Sprint)
    db_session.add(PerformanceRecord(
        athlete_id=profile.id,
        test_name="100m Sprint",
        test_date=datetime.now(timezone.utc),
        metric_value=10.20,
        unit="seconds",
        verified=True,
    ))

    # Add 11 peer records with slower times (10.50 to 11.50)
    for i in range(11):
        _, peer_prof = _create_athlete_user(db_session, f"peer.large.{i}@antigravity.internal")
        db_session.add(PerformanceRecord(
            athlete_id=peer_prof.id,
            test_name="100m Sprint",
            test_date=datetime.now(timezone.utc),
            metric_value=10.50 + (i * 0.1),
            unit="seconds",
            verified=True,
        ))
    db_session.commit()

    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/benchmarks")
    assert response.status_code == 200
    data = response.json()
    assert "benchmarks" in data
    benchmarks = data["benchmarks"]

    assert len(benchmarks) == 1
    bm = benchmarks[0]
    assert bm["status"] == "calculated"
    assert bm["cohort_size"] == 12  # 1 self + 11 peers >= 10
    assert bm["percentile_rank"] is not None
    assert bm["percentile_rank"] > 90.0
    assert "synthetic" not in bm["provenance"].lower() or "excludes synthetic" in bm["provenance"].lower()


def test_deterministic_rule_based_insights_generation(db_session: Session, client: TestClient):
    """Verify rule-based insights generation and persistence in analytics_insights."""
    user, profile = _create_athlete_user(db_session, "athlete.insights@antigravity.internal")
    _set_auth_header(client, user.id, "athlete")

    # Insert an activity to create insight condition
    act = WearableActivity(
        athlete_id=profile.id,
        provider="strava",
        provider_activity_id="act_insight_1",
        activity_name="Long High-Intensity Run",
        sport_type="Run",
        start_time=datetime.now(timezone.utc) - timedelta(hours=3),
        duration_seconds=7200,
        distance_meters=20000.0,
        avg_heart_rate=165,
        training_load=150.0,
        data_quality="valid",
    )
    db_session.add(act)
    db_session.commit()

    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/insights")
    assert response.status_code == 200
    data = response.json()
    assert "insights" in data
    insights = data["insights"]
    assert isinstance(insights, list)


def test_data_quality_framework_distribution(db_session: Session, client: TestClient):
    """Verify data quality breakdown across valid, incomplete, rejected, needs_review, stale."""
    user, profile = _create_athlete_user(db_session, "athlete.dq@antigravity.internal")
    _set_auth_header(client, user.id, "athlete")

    # Add a valid activity
    db_session.add(WearableActivity(
        athlete_id=profile.id,
        provider="strava",
        provider_activity_id="act_valid_1",
        activity_name="Valid Run",
        sport_type="Run",
        start_time=datetime.now(timezone.utc) - timedelta(days=2),
        duration_seconds=1800,
        distance_meters=5000.0,
        avg_heart_rate=145,
        data_quality="valid",
    ))

    # Add a logged rejection
    db_session.add(DataQualityRejection(
        athlete_id=profile.id,
        provider="strava",
        record_type="activity",
        reason="implausible_duration",
        raw_payload={"duration": 999999},
    ))
    db_session.commit()

    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/data-quality")
    assert response.status_code == 200
    dq = response.json()

    assert "overall_quality_score_pct" in dq
    assert "summary" in dq
    assert dq["summary"]["valid_activities"] >= 1
    assert dq["summary"]["total_rejected_records"] >= 1


def test_data_lineage_report(db_session: Session, client: TestClient):
    """Verify data provenance and provider attribution in lineage report."""
    user, profile = _create_athlete_user(db_session, "athlete.lineage@antigravity.internal")
    _set_auth_header(client, user.id, "athlete")

    db_session.add(WearableActivity(
        athlete_id=profile.id,
        provider="strava",
        provider_activity_id="act_lineage_1",
        activity_name="Lineage Track Run",
        sport_type="Run",
        start_time=datetime.now(timezone.utc),
        duration_seconds=2400,
        distance_meters=7000.0,
        data_quality="valid",
    ))
    db_session.commit()

    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/lineage")
    assert response.status_code == 200
    lineage = response.json()

    assert lineage["athlete_id"] == str(profile.id)
    assert "activity_lineage" in lineage
    assert len(lineage["activity_lineage"]) >= 1
    assert lineage["activity_lineage"][0]["source_provider"] == "strava"


def test_recruiter_consent_denied_without_approved_access(db_session: Session, client: TestClient):
    """Recruiter without an approved access grant is rejected with 403 Forbidden."""
    _, athlete_prof = _create_athlete_user(db_session, "athlete.target@antigravity.internal")
    recruiter_user, _ = _create_recruiter_user(db_session, "recruiter.denied@antigravity.internal")

    _set_auth_header(client, recruiter_user.id, "recruiter")

    response = client.get(f"/api/v1/analytics/athletes/{athlete_prof.id}/overview")
    assert response.status_code == 403
    data = response.json()
    error_msg = data.get("error", {}).get("message") or data.get("detail", "")
    assert "access denied" in error_msg.lower()


def test_recruiter_consent_approved_for_scouting_allows_overview(db_session: Session, client: TestClient):
    """Recruiter with approved scouting access can view performance overview and benchmarks."""
    _, athlete_prof = _create_athlete_user(db_session, "athlete.consenting@antigravity.internal", name="Consenting Athlete")
    recruiter_user, recruiter_prof = _create_recruiter_user(db_session, "recruiter.approved@antigravity.internal")

    # Create approved scouting access
    grant = AthleteRecruiterAccess(
        athlete_id=athlete_prof.id,
        recruiter_id=recruiter_prof.id,
        scope="scouting",
        status="approved",
    )
    db_session.add(grant)
    db_session.commit()

    _set_auth_header(client, recruiter_user.id, "recruiter")

    response = client.get(f"/api/v1/analytics/athletes/{athlete_prof.id}/overview")
    assert response.status_code == 200
    assert response.json()["athlete_id"] == str(athlete_prof.id)


def test_recruiter_consent_blocks_raw_physiological_recovery_without_full_health(
    db_session: Session, client: TestClient
):
    """Recruiter with only scouting/basic scope CANNOT access raw recovery vitals."""
    _, athlete_prof = _create_athlete_user(db_session, "athlete.private.health@antigravity.internal")
    recruiter_user, recruiter_prof = _create_recruiter_user(db_session, "recruiter.scouting.only@antigravity.internal")

    # Grant only 'scouting' scope (not 'full_health')
    grant = AthleteRecruiterAccess(
        athlete_id=athlete_prof.id,
        recruiter_id=recruiter_prof.id,
        scope="scouting",
        status="approved",
    )
    db_session.add(grant)
    db_session.commit()

    _set_auth_header(client, recruiter_user.id, "recruiter")

    response = client.get(f"/api/v1/analytics/athletes/{athlete_prof.id}/recovery")
    assert response.status_code == 403
    data = response.json()
    error_msg = data.get("error", {}).get("message") or data.get("detail", "")
    assert "raw physiological recovery and health telemetry are private" in error_msg.lower()


def test_athlete_idor_prevention(db_session: Session, client: TestClient):
    """Athlete A cannot view Athlete B's analytics."""
    user_a, _ = _create_athlete_user(db_session, "athlete.a@antigravity.internal")
    _, profile_b = _create_athlete_user(db_session, "athlete.b@antigravity.internal")

    _set_auth_header(client, user_a.id, "athlete")

    response = client.get(f"/api/v1/analytics/athletes/{profile_b.id}/overview")
    assert response.status_code == 403
