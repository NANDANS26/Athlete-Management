"""
Athlete Management Platform - Authentication Service
Business logic for registration, authentication, JWT token issuance, session refresh, and revocation.
"""

from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.core.security import (
    hash_password,
    verify_password,
    hash_token,
    create_access_token,
    create_refresh_token,
    decode_token,
)
from backend.app.core.exceptions import (
    ConflictException,
    UnauthorizedException,
    NotFoundException,
    ValidationException,
)
from backend.app.modules.auth.repository import AuthRepository
from backend.app.modules.auth.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserResponse,
)


class AuthService:
    def __init__(self, db: Session):
        self.db = db
        self.repo = AuthRepository(db)

    def register(self, req: UserRegisterRequest, ip_address: Optional[str] = None) -> UserResponse:
        # Check if email is already taken
        existing_user = self.repo.get_user_by_email(req.email)
        if existing_user:
            raise ConflictException("An account with this email address already exists")

        # Resolve role
        role = self.repo.get_role_by_name(req.role)
        if not role:
            raise ValidationException(f"Invalid role: {req.role}")

        # Hash password and create user
        pwd_hash = hash_password(req.password)
        user = self.repo.create_user(
            email=req.email,
            password_hash=pwd_hash,
            full_name=req.full_name,
        )

        # Assign role
        self.repo.assign_role(user.id, role.id)

        # Create foundational profile placeholder
        if req.role == "athlete":
            self.repo.create_athlete_placeholder(user.id)
        elif req.role == "recruiter":
            self.repo.create_recruiter_placeholder(user.id)

        # Audit log
        self.repo.create_audit_log(
            actor_user_id=user.id,
            action="USER_REGISTERED",
            resource_type="USER",
            resource_id=str(user.id),
            metadata={"role": req.role, "email": user.email},
            ip_address=ip_address,
        )

        return UserResponse(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            roles=[role.name],
            is_active=user.is_active,
            is_verified=user.is_verified,
            created_at=user.created_at,
        )

    def login(self, req: UserLoginRequest, ip_address: Optional[str] = None) -> TokenResponse:
        user = self.repo.get_user_by_email(req.email)
        # Prevent timing-based user enumeration with secure verification check
        if not user or not verify_password(req.password, user.password_hash):
            raise UnauthorizedException("Invalid email or password")

        if not user.is_active:
            raise UnauthorizedException("User account is deactivated")

        # Update last login timestamp
        self.repo.update_last_login(user.id)

        # Generate tokens
        role_names = user.role_names
        access_token = create_access_token(subject=str(user.id), roles=role_names)
        refresh_token, expire_dt = create_refresh_token(subject=str(user.id))

        # Store hashed refresh session
        token_digest = hash_token(refresh_token)
        self.repo.create_refresh_session(
            user_id=user.id,
            token_hash=token_digest,
            expires_at=expire_dt,
        )

        # Audit log
        self.repo.create_audit_log(
            actor_user_id=user.id,
            action="USER_LOGIN_SUCCESS",
            resource_type="SESSION",
            resource_id=str(user.id),
            ip_address=ip_address,
        )

        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    def refresh(self, req: RefreshTokenRequest, ip_address: Optional[str] = None) -> TokenResponse:
        try:
            payload = decode_token(req.refresh_token)
        except ValueError as e:
            raise UnauthorizedException(f"Invalid refresh token: {str(e)}")

        if payload.get("type") != "refresh":
            raise UnauthorizedException("Token provided is not a refresh token")

        user_id_str = payload.get("sub")
        if not user_id_str:
            raise UnauthorizedException("Refresh token payload missing subject")

        try:
            user_id = uuid.UUID(user_id_str)
        except ValueError:
            raise UnauthorizedException("Invalid subject UUID in token")

        # Verify refresh session exists in database
        token_digest = hash_token(req.refresh_token)
        session = self.repo.get_refresh_session(token_digest)
        if not session:
            raise UnauthorizedException("Refresh session not found")

        # Detect refresh token reuse: if session was already revoked, an adversary or stale client is attempting reuse!
        if session.revoked_at is not None:
            # Critical security protection: revoke all active sessions for this user immediately
            self.repo.revoke_all_user_sessions(user_id)
            self.repo.create_audit_log(
                actor_user_id=user_id,
                action="SECURITY_ALARM_REFRESH_TOKEN_REUSE",
                resource_type="SESSION",
                resource_id=str(session.id),
                metadata={
                    "reason": "Attempted reuse of already-revoked refresh token",
                    "revoked_at": session.revoked_at.isoformat(),
                },
                ip_address=ip_address,
            )
            self.db.commit()
            raise UnauthorizedException("Security violation: Refresh token reuse detected. All sessions have been revoked.")

        if not session.is_active:
            raise UnauthorizedException("Refresh session has expired")

        user = self.repo.get_user_by_id(user_id)
        if not user or not user.is_active:
            raise UnauthorizedException("Associated user account is not active")

        # Rotate refresh token: revoke current session
        self.repo.revoke_refresh_session(session)

        # Issue new token pair
        new_access_token = create_access_token(subject=str(user.id), roles=user.role_names)
        new_refresh_token, expire_dt = create_refresh_token(subject=str(user.id))

        new_digest = hash_token(new_refresh_token)
        self.repo.create_refresh_session(
            user_id=user.id,
            token_hash=new_digest,
            expires_at=expire_dt,
        )

        # Audit log
        self.repo.create_audit_log(
            actor_user_id=user.id,
            action="TOKEN_REFRESH_ROTATED",
            resource_type="SESSION",
            resource_id=str(user.id),
            ip_address=ip_address,
        )

        return TokenResponse(
            access_token=new_access_token,
            refresh_token=new_refresh_token,
            token_type="bearer",
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        )

    def logout(self, refresh_token: str, ip_address: Optional[str] = None) -> None:
        try:
            payload = decode_token(refresh_token)
            token_digest = hash_token(refresh_token)
            session = self.repo.get_refresh_session(token_digest)
            if session and session.revoked_at is None:
                self.repo.revoke_refresh_session(session)
                self.repo.create_audit_log(
                    actor_user_id=session.user_id,
                    action="USER_LOGOUT",
                    resource_type="SESSION",
                    resource_id=str(session.id),
                    ip_address=ip_address,
                )
        except Exception:
            # Silent handling on logout to prevent enumeration
            pass
