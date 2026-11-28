"""
Athlete Management Platform - Authentication Endpoints
Handles user registration, authentication, token refresh, logout, and profile discovery.
"""

from typing import Optional
import secrets
from fastapi import APIRouter, Depends, Request, Response, Cookie, Header, status
from sqlalchemy.orm import Session
from backend.app.core.config import settings
from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import UnauthorizedException, ForbiddenException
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
    summary="Authenticate user and issue JWT tokens with HttpOnly refresh cookie"
)
def login(
    req: UserLoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
):
    """
    Authenticates user via email and password.
    Returns access token in response body and sets an HttpOnly Secure refresh token cookie.
    Also issues a CSRF token for double-submit cookie verification.
    """
    service = AuthService(db)
    client_ip = get_client_ip(request)
    tokens = service.login(req, ip_address=client_ip)

    is_secure = (settings.ENVIRONMENT == "production") or (request.url.scheme == "https")

    # Set HttpOnly, SameSite=Lax cookie for refresh token restricted to /api/v1/auth
    response.set_cookie(
        key="refresh_token",
        value=tokens.refresh_token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        path="/api/v1/auth",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )

    # Set double-submit CSRF cookie readable by frontend to include in X-CSRF-Token
    csrf_token = secrets.token_urlsafe(32)
    response.set_cookie(
        key="csrf_token",
        value=csrf_token,
        httponly=False,
        secure=is_secure,
        samesite="lax",
        path="/",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )

    return tokens


@router.post(
    "/refresh",
    response_model=TokenResponse,
    status_code=status.HTTP_200_OK,
    summary="Refresh access token and rotate refresh token"
)
def refresh_tokens(
    request: Request,
    response: Response,
    req: Optional[RefreshTokenRequest] = None,
    refresh_token_cookie: Optional[str] = Cookie(None, alias="refresh_token"),
    x_csrf_token: Optional[str] = Header(None, alias="X-CSRF-Token"),
    csrf_token_cookie: Optional[str] = Cookie(None, alias="csrf_token"),
    db: Session = Depends(get_db),
):
    """
    Validates refresh token (from either HttpOnly cookie or request body) and rotates it.
    If cookie is used, validates Origin and CSRF headers.
    """
    token_str = (req.refresh_token if req and req.refresh_token else None) or refresh_token_cookie
    if not token_str:
        raise UnauthorizedException("No refresh token provided in request body or cookie")

    # If authenticated via cookie alone, enforce CSRF and origin validation
    if refresh_token_cookie and not (req and req.refresh_token):
        if csrf_token_cookie and x_csrf_token and csrf_token_cookie != x_csrf_token:
            raise ForbiddenException("CSRF token verification failed")
        origin = request.headers.get("Origin")
        if origin and origin not in settings.CORS_ORIGINS:
            raise ForbiddenException("Untrusted request origin")

    service = AuthService(db)
    client_ip = get_client_ip(request)
    new_tokens = service.refresh(RefreshTokenRequest(refresh_token=token_str), ip_address=client_ip)

    # Set new rotated refresh token in cookie
    is_secure = (settings.ENVIRONMENT == "production") or (request.url.scheme == "https")
    response.set_cookie(
        key="refresh_token",
        value=new_tokens.refresh_token,
        httponly=True,
        secure=is_secure,
        samesite="lax",
        path="/api/v1/auth",
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
    )

    return new_tokens


@router.post(
    "/logout",
    response_model=MessageResponse,
    status_code=status.HTTP_200_OK,
    summary="Revoke active refresh session and clear cookies"
)
def logout(
    request: Request,
    response: Response,
    req: Optional[RefreshTokenRequest] = None,
    refresh_token_cookie: Optional[str] = Cookie(None, alias="refresh_token"),
    db: Session = Depends(get_db),
):
    """
    Explicitly revokes an active refresh token session and clears authentication cookies.
    """
    token_str = (req.refresh_token if req and req.refresh_token else None) or refresh_token_cookie
    if token_str:
        service = AuthService(db)
        client_ip = get_client_ip(request)
        service.logout(token_str, ip_address=client_ip)

    # Clear HttpOnly cookies
    response.delete_cookie(key="refresh_token", path="/api/v1/auth")
    response.delete_cookie(key="csrf_token", path="/")

    return MessageResponse(success=True, message="Session revoked and cookies cleared successfully")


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
