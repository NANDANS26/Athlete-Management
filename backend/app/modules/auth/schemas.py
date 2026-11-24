"""
Athlete Management Platform - Auth Pydantic Schemas
Strict request and response validation for authentication and user identities.
"""

from datetime import datetime
from typing import List, Optional, Literal
import uuid
from pydantic import BaseModel, EmailStr, Field, ConfigDict


class UserRegisterRequest(BaseModel):
    email: EmailStr = Field(..., description="Unique user email address")
    password: str = Field(..., min_length=8, max_length=128, description="Plaintext password, min 8 characters")
    full_name: str = Field(..., min_length=2, max_length=100, description="Full legal or athletic display name")
    role: Literal["athlete", "recruiter"] = Field(
        default="athlete",
        description="Assigned role: 'athlete' or 'recruiter'"
    )


class UserLoginRequest(BaseModel):
    email: EmailStr = Field(..., description="Registered user email")
    password: str = Field(..., min_length=1, description="Account password")


class RefreshTokenRequest(BaseModel):
    refresh_token: Optional[str] = Field(default=None, description="Valid JWT refresh token (optional if provided via HttpOnly cookie)")


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Access token expiration in seconds")


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    roles: List[str]
    is_active: bool
    is_verified: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class MessageResponse(BaseModel):
    success: bool = True
    message: str
