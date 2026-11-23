"""
Athlete Management Platform - Database Models Index
Exports all SQLAlchemy models for clean imports and Alembic autogenerate discovery.
"""

from backend.app.database.base import Base
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.session import RefreshSession
from backend.app.database.models.audit import AuditLog
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile

__all__ = [
    "Base",
    "User",
    "Role",
    "UserRole",
    "RefreshSession",
    "AuditLog",
    "AthleteProfile",
    "RecruiterProfile",
]
