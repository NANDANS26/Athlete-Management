"""
Integration tests for PostgreSQL database models, constraints, and relationships.
"""

import uuid
import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.session import RefreshSession
from backend.app.database.models.audit import AuditLog
from backend.app.core.security import hash_password, hash_token


def test_database_connection(db_session: Session):
    assert db_session.is_active is True


def test_create_user_and_unique_email_constraint(db_session: Session):
    email = f"athlete_{uuid.uuid4().hex[:8]}@example.com"
    user1 = User(
        email=email,
        password_hash=hash_password("Pass12345!"),
        full_name="Alex Runner",
    )
    db_session.add(user1)
    db_session.flush()

    assert user1.id is not None
    assert user1.is_active is True

    # Attempt to insert duplicate email
    user2 = User(
        email=email,
        password_hash=hash_password("DifferentPass123!"),
        full_name="Duplicate Runner",
    )
    db_session.add(user2)
    with pytest.raises(IntegrityError):
        db_session.flush()


def test_user_role_assignment(db_session: Session):
    user = User(
        email=f"user_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass12345!"),
        full_name="Jordan Field",
    )
    db_session.add(user)
    db_session.flush()

    athlete_role = db_session.query(Role).filter(Role.name == "athlete").first()
    assert athlete_role is not None

    user_role = UserRole(user_id=user.id, role_id=athlete_role.id)
    db_session.add(user_role)
    db_session.flush()

    assert user.role_names == ["athlete"]


def test_athlete_profile_relationship(db_session: Session):
    user = User(
        email=f"athlete_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass12345!"),
        full_name="Sprint Champion",
    )
    db_session.add(user)
    db_session.flush()

    profile = AthleteProfile(
        user_id=user.id,
        sport="Athletics",
        position="Sprinter",
        height_cm=185.0,
        weight_kg=78.5,
        country="USA",
        city="Eugene",
    )
    db_session.add(profile)
    db_session.flush()

    assert user.athlete_profile is not None
    assert user.athlete_profile.sport == "Athletics"
    assert user.athlete_profile.height_cm == 185.0


def test_recruiter_profile_relationship(db_session: Session):
    user = User(
        email=f"recruiter_{uuid.uuid4().hex[:8]}@example.com",
        password_hash=hash_password("Pass12345!"),
        full_name="Scout Master",
    )
    db_session.add(user)
    db_session.flush()

    profile = RecruiterProfile(
        user_id=user.id,
        organization="Apex Sports Club",
        designation="Lead Scout",
    )
    db_session.add(profile)
    db_session.flush()

    assert user.recruiter_profile is not None
    assert user.recruiter_profile.organization == "Apex Sports Club"
