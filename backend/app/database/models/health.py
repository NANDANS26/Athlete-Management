"""
Athlete Management Platform - Health, Recovery, and Wearables Models
"""

from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, TimestampMixin


class HealthMetricType(Base):
    __tablename__ = "health_metric_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class HealthMetricRecord(Base, TimestampMixin):
    __tablename__ = "health_metric_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    metric_type_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("health_metric_types.id", ondelete="SET NULL"), nullable=True)
    metric_code: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)  # google_fit, strava, bluetooth, manual
    device_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    data_quality: Mapped[str] = mapped_column(String(30), default="verified", nullable=False)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
    metric_type: Mapped[Optional["HealthMetricType"]] = relationship("HealthMetricType")


class WearableDevice(Base):
    __tablename__ = "wearable_devices"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    device_type: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)  # google_fit, strava, bluetooth
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class WearableConnection(Base, TimestampMixin):
    __tablename__ = "wearable_connections"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    device_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    is_connected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    battery_level: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    encrypted_access_token: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)
    encrypted_refresh_token: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    __table_args__ = (
        UniqueConstraint("athlete_id", "device_type", name="uq_athlete_wearable"),
    )

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class RecoveryRecord(Base):
    __tablename__ = "recovery_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    recovery_score: Mapped[float] = mapped_column(Float, nullable=False)  # 0 to 100%
    fatigue_level: Mapped[Optional[float]] = mapped_column(Float, nullable=True)  # 0 to 100%
    sleep_quality_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    resting_hr: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class InjuryRecord(Base, TimestampMixin):
    __tablename__ = "injury_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    body_part: Mapped[str] = mapped_column(String(100), nullable=False, index=True)  # Knee, Hamstring, Ankle, Shoulder...
    injury_name: Mapped[str] = mapped_column(String(200), nullable=False)
    severity: Mapped[str] = mapped_column(String(30), default="moderate", nullable=False)  # mild, moderate, severe
    status: Mapped[str] = mapped_column(String(30), default="active", nullable=False)  # active, recovering, healed
    diagnosed_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    resolved_date: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(1000), nullable=True)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
