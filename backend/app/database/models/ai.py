"""
Athlete Management Platform - AI & Model Traceability Models
Foundation for future custom-trained ML models and explainable inferences.
"""

from datetime import datetime, timezone
from typing import Optional, Any
import uuid
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.database.base import Base, TimestampMixin


class MLModel(Base, TimestampMixin):
    __tablename__ = "ml_models"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    task_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # injury_screening, anomaly_detection, scouting_match
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)


class MLModelVersion(Base):
    __tablename__ = "ml_model_versions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    model_id: Mapped[int] = mapped_column(Integer, ForeignKey("ml_models.id", ondelete="CASCADE"), nullable=False, index=True)
    version_tag: Mapped[str] = mapped_column(String(50), nullable=False)  # e.g. "v1.0.0"
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    model_artifact_path: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    evaluation_metrics: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    model: Mapped["MLModel"] = relationship("MLModel")


class MLPrediction(Base):
    __tablename__ = "ml_predictions"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    model_version_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("ml_model_versions.id", ondelete="SET NULL"), nullable=True)
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    prediction_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # injury_risk, performance_forecast, recovery_readiness
    predicted_value: Mapped[str] = mapped_column(String(100), nullable=False)
    confidence_score: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    explanation_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class MLRecommendation(Base, TimestampMixin):
    __tablename__ = "ml_recommendations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # training, nutrition, recovery, pacing
    recommendation_text: Mapped[str] = mapped_column(String(1000), nullable=False)
    is_actioned: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
