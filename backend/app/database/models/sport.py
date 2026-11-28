"""
Athlete Management Platform - Sports and Profile Extension Models
"""

from datetime import datetime, timezone
from typing import Optional, List
import uuid
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, TimestampMixin


class Sport(Base):
    __tablename__ = "sports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False, default="team")  # team, individual, combat, endurance
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    positions: Mapped[List["SportPosition"]] = relationship("SportPosition", back_populates="sport", cascade="all, delete-orphan")


class SportPosition(Base):
    __tablename__ = "sport_positions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    sport_id: Mapped[int] = mapped_column(Integer, ForeignKey("sports.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    code: Mapped[Optional[str]] = mapped_column(String(10), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)

    __table_args__ = (
        UniqueConstraint("sport_id", "name", name="uq_sport_position"),
    )

    sport: Mapped["Sport"] = relationship("Sport", back_populates="positions")


class Team(Base, TimestampMixin):
    __tablename__ = "teams"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False, index=True)
    sport_id: Mapped[int] = mapped_column(Integer, ForeignKey("sports.id"), nullable=False)
    organization_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("organizations.id", ondelete="SET NULL"), nullable=True)
    country: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)

    sport: Mapped["Sport"] = relationship("Sport")
    organization: Mapped[Optional["Organization"]] = relationship("Organization")


class AthleteSportProfile(Base, TimestampMixin):
    __tablename__ = "athlete_sport_profiles"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    sport_id: Mapped[int] = mapped_column(Integer, ForeignKey("sports.id", ondelete="CASCADE"), nullable=False)
    primary_position_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("sport_positions.id", ondelete="SET NULL"), nullable=True)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    skill_level: Mapped[str] = mapped_column(String(50), default="intermediate", nullable=False)  # amateur, semi-pro, professional, elite

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
    sport: Mapped["Sport"] = relationship("Sport")
    position: Mapped[Optional["SportPosition"]] = relationship("SportPosition")


class AthleteMeasurement(Base):
    __tablename__ = "athlete_measurements"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    height_cm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    weight_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    body_fat_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    muscle_mass_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    wingspan_cm: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class AthleteGoal(Base, TimestampMixin):
    __tablename__ = "athlete_goals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    category: Mapped[str] = mapped_column(String(50), default="performance", nullable=False)  # performance, fitness, nutrition, recruitment
    target_value: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    current_value: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    target_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
