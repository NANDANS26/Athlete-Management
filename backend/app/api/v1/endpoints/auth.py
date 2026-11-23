"""
Athlete Management Platform - Authentication Endpoints
Handles user registration, authentication, token refresh, logout, and profile discovery.
"""

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.orm import Session
from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.core.dependencies import get_current_user
from backend.app.modules.auth.schemas import (
    UserRegisterRequest,
    UserLoginRequest,
    RefreshTokenRequest,
    TokenResponse,
    UserResponse,
    MessageResponse,
)
from backend.app.modules.auth.service import AuthService

router = APIRouter(prefix="/auth", tags=["Authentication & Identity"])


def get_client_ip(request: Request) -> str:
    """Extract client IP from proxy headers or connection."""
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Register a new user account"
)
def register(
    req: UserRegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Registers a new user (athlete or recruiter).
    Creates foundational database profile record and initial role assignment.
    """
    service = AuthService(db)
    client_ip = get_client_ip(request)
    return service.register(req, ip_address=client_ip)


@router.post(
    "/login",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Authenticate user and issue JWT tokens"
)
def login(
    req: UserLoginRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Authenticates user via email and password.
    Returns access token and cryptographically hashed refresh session.
    """
    service = AuthService(db)
    client_ip = get_client_ip(request)
    return service.login(req, ip_address=client_ip)


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token and rotate refresh token"
)
def refresh_tokens(
    req: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Validates refresh token and rotates it, revoking previous session and returning a fresh token pair.
    """
    service = AuthService(db)
    client_ip = get_client_ip(request)
    return service.refresh(req, ip_address=client_ip)


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke active refresh session"
)
def logout(
    req: RefreshTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    """
    Explicitly revokes an active refresh token session.
    """
    service = AuthService(db)
    client_ip = get_client_ip(request)
    service.logout(req.refresh_token, ip_address=client_ip)
    return MessageResponse(success=True, message="Session revoked successfully")


@router.get(
    "/me",
    response_model=UserResponse,
    status_code=status.HTTP_200_OK,
    summary="Get current authenticated user profile"
)
def get_me(
    current_user: User = Depends(get_current_user),
):
    """
    Returns user details and assigned roles for the caller's JWT token.
    """
    return UserResponse(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        roles=current_user.role_names,
        is_active=current_user.is_active,
        is_verified=current_user.is_verified,
        created_at=current_user.created_at,
    )
