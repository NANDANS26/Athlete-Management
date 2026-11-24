"""
Athlete Management Platform - Authentication Repository
Database access layer for User, Role, Session, and AuditLog entities.
"""

from datetime import datetime, timezone
from typing import Optional, List, Any
import uuid
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.session import RefreshSession
from backend.app.database.models.audit import AuditLog
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile


class AuthRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_user_by_email(self, email: str) -> Optional[User]:
        stmt = select(User).where(User.email == email.lower().strip())
        return self.db.execute(stmt).scalar_one_or_none()

    def get_user_by_id(self, user_id: uuid.UUID) -> Optional[User]:
        stmt = select(User).where(User.id == user_id)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_role_by_name(self, name: str) -> Optional[Role]:
        stmt = select(Role).where(Role.name == name)
        return self.db.execute(stmt).scalar_one_or_none()

    def create_user(
        self,
        email: str,
        password_hash: str,
        full_name: str,
    ) -> User:
        user = User(
            email=email.lower().strip(),
            password_hash=password_hash,
            full_name=full_name.strip(),
            is_active=True,
            is_verified=False,
        )
        self.db.add(user)
        self.db.flush()
        return user

    def assign_role(self, user_id: uuid.UUID, role_id: int) -> UserRole:
        user_role = UserRole(user_id=user_id, role_id=role_id)
        self.db.add(user_role)
        self.db.flush()
        return user_role

    def create_athlete_placeholder(self, user_id: uuid.UUID) -> AthleteProfile:
        profile = AthleteProfile(
            user_id=user_id,
            sport="Unspecified",
            verification_status="unverified",
        )
        self.db.add(profile)
        self.db.flush()
        return profile

    def create_recruiter_placeholder(self, user_id: uuid.UUID) -> RecruiterProfile:
        profile = RecruiterProfile(
            user_id=user_id,
            organization="Independent / Pending",
            verification_status="pending",
        )
        self.db.add(profile)
        self.db.flush()
        return profile

    def update_last_login(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(User)
            .where(User.id == user_id)
            .values(last_login_at=datetime.now(timezone.utc))
        )
        self.db.execute(stmt)

    def create_refresh_session(
        self,
        user_id: uuid.UUID,
        token_hash: str,
        expires_at: datetime,
    ) -> RefreshSession:
        session = RefreshSession(
            user_id=user_id,
            token_hash=token_hash,
            expires_at=expires_at,
        )
        self.db.add(session)
        self.db.flush()
        return session

    def get_refresh_session(self, token_hash: str) -> Optional[RefreshSession]:
        stmt = select(RefreshSession).where(RefreshSession.token_hash == token_hash)
        return self.db.execute(stmt).scalar_one_or_none()

    def get_latest_active_session_for_user(self, user_id: uuid.UUID) -> Optional[RefreshSession]:
        stmt = (
            select(RefreshSession)
            .where(
                RefreshSession.user_id == user_id,
                RefreshSession.revoked_at.is_(None),
                RefreshSession.expires_at > datetime.now(timezone.utc),
            )
            .order_by(RefreshSession.created_at.desc())
        )
        return self.db.execute(stmt).scalars().first()

    def revoke_refresh_session(self, session: RefreshSession) -> None:
        session.revoked_at = datetime.now(timezone.utc)
        self.db.add(session)
        self.db.flush()

    def revoke_all_user_sessions(self, user_id: uuid.UUID) -> None:
        stmt = (
            update(RefreshSession)
            .where(RefreshSession.user_id == user_id, RefreshSession.revoked_at.is_(None))
            .values(revoked_at=datetime.now(timezone.utc))
        )
        self.db.execute(stmt)

    def create_audit_log(
        self,
        actor_user_id: Optional[uuid.UUID],
        action: str,
        resource_type: str,
        resource_id: Optional[str] = None,
        metadata: Optional[dict[str, Any]] = None,
        ip_address: Optional[str] = None,
    ) -> AuditLog:
        log = AuditLog(
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            metadata_=metadata,
            ip_address=ip_address,
        )
        self.db.add(log)
        self.db.flush()
        return log
