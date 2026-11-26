"""
Athlete Management Platform - Athlete Analytics & Data Quality Models
Provides storage for deterministic, explainable athlete insights and rejected telemetry audit logs.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any
import uuid
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base


class AnalyticsInsight(Base):
    """
    Deterministic, rule-based longitudinal insights derived from verified telemetry.
    Stores strict calculation metadata, versioning, and provenance references.
    """
    __tablename__ = "analytics_insights"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("athlete_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    category: Mapped[str] = mapped_column(String(50), nullable=False, index=True)  # workload, recovery, performance, data_quality
    severity: Mapped[str] = mapped_column(String(20), default="info", nullable=False)  # info, positive, warning, critical
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    summary: Mapped[str] = mapped_column(String(1000), nullable=False)
    calculation_version: Mapped[str] = mapped_column(String(20), default="1.0.0", nullable=False)
    input_window_start: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    input_window_end: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    provenance_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class DataQualityRejection(Base):
    """
    Audit log of rejected telemetry records containing reason and original raw payload.
    Ensures zero silent data dropping during normalization and ingestion.
    """
    __tablename__ = "data_quality_rejections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("athlete_profiles.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    provider: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    record_type: Mapped[str] = mapped_column(String(50), nullable=False)  # activity, heart_rate, recovery, sleep
    reason: Mapped[str] = mapped_column(String(255), nullable=False)
    raw_payload: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    rejected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
