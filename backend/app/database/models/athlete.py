"""
Athlete Management Platform - AthleteProfile Model
Foundational athlete profile entity.
"""

from datetime import date
from typing import Optional
import uuid
from sqlalchemy import String, Integer, Float, Date, Boolean, ForeignKey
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
    body_fat: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    muscle_mass: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    resting_heart_rate: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
    )
    sleep_hours: Mapped[Optional[float]] = mapped_column(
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
    past_injuries: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
    )
    medical_conditions: Mapped[Optional[str]] = mapped_column(
        String(1000),
        nullable=True,
    )
    allergies: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    training_goal: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
    )
    training_intensity: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    diet_type: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    water_intake_liters: Mapped[Optional[float]] = mapped_column(
        Float,
        nullable=True,
    )
    eating_habits: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    takes_supplements: Mapped[Optional[bool]] = mapped_column(
        Boolean,
        default=False,
        nullable=True,
    )
    supplement_list: Mapped[Optional[str]] = mapped_column(
        String(500),
        nullable=True,
    )
    journey_start_date: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    preferred_training_time: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
    )
    schedule_set: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    onboarding_completed: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )
    is_fixture: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        nullable=False,
    )

    user: Mapped["User"] = relationship("User", back_populates="athlete_profile")
