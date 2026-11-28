"""
Athlete Management Platform - RecruiterProfile Model
Foundational recruiter profile entity.
"""

from typing import Optional, Any
import uuid
from sqlalchemy import String, Integer, Boolean, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.database.base import Base, TimestampMixin


class RecruiterProfile(Base, TimestampMixin):
    __tablename__ = "recruiter_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
        index=True,
    )
    organization: Mapped[str] = mapped_column(
        String(200),
        nullable=False,
        index=True,
    )
    designation: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    organization_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    recruiter_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    sport_specialization: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )
    experience_years: Mapped[Optional[int]] = mapped_column(
        Integer,
        default=0,
        nullable=True,
    )
    age_group: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    region: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    phone: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    goals: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
    )
    verification_status: Mapped[str] = mapped_column(
        String(30),
        default="pending",
        nullable=False,
        index=True,
    )
    profile_complete: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    profile_info: Mapped[Optional[dict[str, Any]]] = mapped_column(
        JSONB,
        nullable=True,
    )

    user: Mapped["User"] = relationship("User", back_populates="recruiter_profile")
