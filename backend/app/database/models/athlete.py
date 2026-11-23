"""
Athlete Management Platform - AthleteProfile Model
Foundational athlete profile entity.
"""

from datetime import date
from typing import Optional
import uuid
from sqlalchemy import String, Integer, Float, Date, ForeignKey
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.database.base import Base, TimestampMixin


class AthleteProfile(Base, TimestampMixin):
    __tablename__ = "athlete_profiles"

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
    sport: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        index=True,
    )
    position: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )
    date_of_birth: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
    )
    gender: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
    )
    height_cm: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    weight_kg: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    country: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        index=True,
    )
    city: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
    )
    profile_image_url: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    bio: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
    )
    experience_years: Mapped[Optional[int]] = mapped_column(
        Integer,
        default=0,
        nullable=True,
    )
    verification_status: Mapped[str] = mapped_column(
        String(30),
        default="unverified",
        nullable=False,
        index=True,
    )

    user: Mapped["User"] = relationship("User", back_populates="athlete_profile")
