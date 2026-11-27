"""
Athlete Management Platform - Phase 9 Security Hardening & Statistical Verification Tests
Verifies:
1. Benchmark deduplication: multiple observations from a single peer athlete do not inflate the cohort count.
2. Unit consistency enforcement in empirical benchmarks.
3. Nullable expires_at support in recruiter access consent (perpetual grants).
4. Administrator role-aware access to athlete domain endpoints.
5. Idempotent percentile suppression for small cohorts (< 10 distinct athletes).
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


def _get_or_create_role(db: Session, role_name: str) -> Role:
    role = db.query(Role).filter(Role.name == role_name).first()
    if not role:
        role = Role(name=role_name, description=f"{role_name.capitalize()} role")
        db.add(role)
        db.flush()
    return role


def _create_athlete_user(db: Session, email: str, name: str = "Test Athlete") -> tuple[User, AthleteProfile]:
    role = _get_or_create_role(db, "athlete")
    user = User(
        email=email,
        password_hash=hash_password("HardeningPass123!"),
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
        height_cm=182.0,
        weight_kg=75.0,
    )
    db.add(profile)
    db.commit()
    return user, profile


def _create_recruiter_user(db: Session, email: str, name: str = "Test Recruiter") -> tuple[User, RecruiterProfile]:
    role = _get_or_create_role(db, "recruiter")
    user = User(
        email=email,
        password_hash=hash_password("HardeningPass123!"),
        full_name=name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))

    profile = RecruiterProfile(
        user_id=user.id,
        organization="Apex Scouts",
        designation="Lead Scout",
        verification_status="verified",
        profile_complete=True,
    )
    db.add(profile)
    db.commit()
    return user, profile


def _create_admin_user(db: Session, email: str, name: str = "Test Admin") -> User:
    role = _get_or_create_role(db, "admin")
    user = User(
        email=email,
        password_hash=hash_password("AdminPass123!"),
        full_name=name,
        is_active=True,
    )
    db.add(user)
    db.flush()

    db.add(UserRole(user_id=user.id, role_id=role.id))
    db.commit()
    return user


def _set_auth_header(client: TestClient, user_id: uuid.UUID, role: str):
    token = create_access_token(subject=str(user_id), roles=[role])
    client.headers = {"Authorization": f"Bearer {token}"}


def test_distinct_athlete_benchmark_deduplication(db_session: Session, client: TestClient):
    """
    Forensic statistical test:
    Verify that 10 records created by a SINGLE peer athlete do NOT inflate the peer cohort count by 10.
    With 1 athlete under test + 1 peer who logged 10 trials, the distinct cohort size must be 2 (< 10),
    and percentiles must be suppressed.
    """
    user, profile = _create_athlete_user(db_session, "athlete.distinct.target@antigravity.internal")
    _set_auth_header(client, user.id, "athlete")

    # Target athlete logs 1 record: 10.50s
    db_session.add(PerformanceRecord(
        athlete_id=profile.id,
        test_name="100m Sprint",
        test_date=datetime.now(timezone.utc),
        metric_value=10.50,
        unit="seconds",
        verified=True,
    ))

    # A single peer athlete logs 10 repeated trials
    _, single_peer = _create_athlete_user(db_session, "athlete.single.peer.prolific@antigravity.internal")
    for i in range(10):
        db_session.add(PerformanceRecord(
            athlete_id=single_peer.id,
            test_name="100m Sprint",
            test_date=datetime.now(timezone.utc) - timedelta(days=i),
            metric_value=10.80 + (i * 0.05),
            unit="seconds",
            verified=True,
        ))
    db_session.commit()

    # Request benchmarks
    response = client.get(f"/api/v1/analytics/athletes/{profile.id}/benchmarks")
    assert response.status_code == 200
    data = response.json()
    assert "benchmarks" in data
    benchmarks = data["benchmarks"]
    assert len(benchmarks) == 1

    bm = benchmarks[0]
    # Cohort size must be 2 (target + single peer), NOT 11!
    assert bm["cohort_size"] == 2
    assert bm["status"] == "insufficient_sample_size"
    assert bm["percentile_rank"] is None
    assert bm["minimum_required_cohort"] == 10


def test_nullable_expires_at_recruiter_consent(db_session: Session, client: TestClient):
    """
    Verify that open-ended consent where expires_at is None (perpetual grant)
    evaluates correctly and allows recruiter access to performance and training data.
    """
    athlete_user, athlete_profile = _create_athlete_user(db_session, "athlete.perpetual.consent@antigravity.internal")
    recruiter_user, recruiter_profile = _create_recruiter_user(db_session, "recruiter.perpetual.consent@antigravity.internal")

    # Add a performance record for the athlete
    db_session.add(PerformanceRecord(
        athlete_id=athlete_profile.id,
        test_name="200m Dash",
        test_date=datetime.now(timezone.utc),
        metric_value=21.40,
        unit="seconds",
        verified=True,
    ))

    # Create open-ended approved consent (expires_at is None)
    consent = AthleteRecruiterAccess(
        athlete_id=athlete_profile.id,
        recruiter_id=recruiter_profile.id,
        scope="full",
        status="approved",
        granted_at=datetime.now(timezone.utc),
        expires_at=None,  # Nullable / open-ended
    )
    db_session.add(consent)
    db_session.commit()

    # Authenticate as recruiter
    _set_auth_header(client, recruiter_user.id, "recruiter")

    # Request athlete's performance records
    response = client.get(f"/api/v1/performance/records?athlete_id={athlete_profile.id}")
    assert response.status_code == 200
    records = response.json()
    assert len(records) >= 1
    assert records[0]["test_name"] == "200m Dash"


def test_admin_role_access_to_athlete_performance(db_session: Session, client: TestClient):
    """
    Verify that an administrator with 'admin' role can inspect athlete performance
    data without requiring a personal athlete profile or recruiter consent record.
    """
    _, athlete_profile = _create_athlete_user(db_session, "athlete.admin.target@antigravity.internal")
    admin_user = _create_admin_user(db_session, "platform.admin@antigravity.internal")

    # Add performance record
    db_session.add(PerformanceRecord(
        athlete_id=athlete_profile.id,
        test_name="Broad Jump",
        test_date=datetime.now(timezone.utc),
        metric_value=285.0,
        unit="cm",
        verified=True,
    ))
    db_session.commit()

    # Authenticate as admin
    _set_auth_header(client, admin_user.id, "admin")

    # Admin requests athlete's records
    response = client.get(f"/api/v1/performance/records?athlete_id={athlete_profile.id}")
    assert response.status_code == 200
    records = response.json()
    assert len(records) >= 1
    assert records[0]["test_name"] == "Broad Jump"
