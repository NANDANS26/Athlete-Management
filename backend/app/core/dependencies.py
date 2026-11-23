"""
Athlete Management Platform - Request Dependencies & Authorization Guards
JWT extraction, user validation, and role-based access control (RBAC).
"""

from typing import List, Optional
import uuid
from fastapi import Depends, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.core.security import decode_token
from backend.app.core.exceptions import UnauthorizedException, ForbiddenException
from backend.app.modules.auth.repository import AuthRepository

# HTTP Bearer scheme for Authorization: Bearer <token>
security_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Validate Bearer JWT access token and return active User entity."""
    if not credentials or not credentials.credentials:
        raise UnauthorizedException("Authentication token required in Authorization header")

    token = credentials.credentials
    try:
        payload = decode_token(token)
    except ValueError as e:
        raise UnauthorizedException(f"Invalid authentication token: {str(e)}")

    if payload.get("type") != "access":
        raise UnauthorizedException("Supplied token is not an access token")

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise UnauthorizedException("Token payload missing subject identifier")

    try:
        user_id = uuid.UUID(user_id_str)
    except ValueError:
        raise UnauthorizedException("Invalid subject UUID in token")

    repo = AuthRepository(db)
    user = repo.get_user_by_id(user_id)
    if not user:
        raise UnauthorizedException("User account associated with token no longer exists")

    if not user.is_active:
        raise UnauthorizedException("User account has been deactivated")

    return user


def require_roles(*allowed_roles: str):
    """
    Factory creating a role-enforcement dependency.
    Grants access if the user has ANY of the specified allowed_roles.
    """
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        user_roles = current_user.role_names
        # Check if user has any of the allowed roles
        has_permission = any(role in allowed_roles for role in user_roles)
        if not has_permission:
            raise ForbiddenException(
                f"Access denied. Requires one of roles: {list(allowed_roles)}. Your roles: {user_roles}"
            )
        return current_user

    return role_checker


# Convenience role dependencies
require_athlete = require_roles("athlete", "admin")
require_recruiter = require_roles("recruiter", "admin")
require_admin = require_roles("admin")
