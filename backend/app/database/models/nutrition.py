"""
Athlete Management Platform - Nutrition Domain Models
"""

from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, TimestampMixin


class FoodCatalog(Base):
    __tablename__ = "food_catalog"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(150), unique=True, nullable=False, index=True)
    serving_unit: Mapped[str] = mapped_column(String(50), default="100g", nullable=False)
    calories: Mapped[float] = mapped_column(Float, nullable=False)
    protein_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    carbs_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fats_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fiber_g: Mapped[Optional[float]] = mapped_column(Float, default=0.0, nullable=True)


class NutritionMeal(Base, TimestampMixin):
    __tablename__ = "nutrition_meals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    meal_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # Breakfast, Lunch, Dinner, Snack
    food_name: Mapped[str] = mapped_column(String(200), nullable=False)
    calories: Mapped[float] = mapped_column(Float, nullable=False)
    protein_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    carbs_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    fats_g: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    meal_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class HydrationLog(Base):
    __tablename__ = "hydration_logs"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    volume_ml: Mapped[float] = mapped_column(Float, nullable=False)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class NutritionGoal(Base, TimestampMixin):
    __tablename__ = "nutrition_goals"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), unique=True, nullable=False, index=True)
    daily_calories: Mapped[float] = mapped_column(Float, default=2500.0, nullable=False)
    daily_protein_g: Mapped[float] = mapped_column(Float, default=150.0, nullable=False)
    daily_carbs_g: Mapped[float] = mapped_column(Float, default=300.0, nullable=False)
    daily_fats_g: Mapped[float] = mapped_column(Float, default=70.0, nullable=False)
    daily_water_ml: Mapped[float] = mapped_column(Float, default=3000.0, nullable=False)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
