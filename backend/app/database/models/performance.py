"""
Athlete Management Platform - Performance Domain Models
"""

from datetime import datetime, timezone
from typing import Optional
import uuid
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, TimestampMixin


class PerformanceTest(Base):
    __tablename__ = "performance_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(50), nullable=False)  # speed, strength, power, endurance, agility
    unit: Mapped[str] = mapped_column(String(20), nullable=False)  # sec, cm, kg, km, bpm
    description: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)


class PerformanceRecord(Base, TimestampMixin):
    __tablename__ = "performance_records"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    test_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("performance_tests.id", ondelete="SET NULL"), nullable=True, index=True)
    test_name: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    metric_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    test_date: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(50), default="manual", nullable=False)  # manual, coach_verified, wearable, legacy_fixture
    verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
    test: Mapped[Optional["PerformanceTest"]] = relationship("PerformanceTest")


class PerformanceBenchmark(Base):
    __tablename__ = "performance_benchmarks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    test_id: Mapped[int] = mapped_column(Integer, ForeignKey("performance_tests.id", ondelete="CASCADE"), nullable=False, index=True)
    sport_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("sports.id", ondelete="CASCADE"), nullable=True)
    tier: Mapped[str] = mapped_column(String(50), nullable=False)  # elite, collegiate, high_school, peer_average
    gender: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    benchmark_value: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)

    test: Mapped["PerformanceTest"] = relationship("PerformanceTest")
    sport: Mapped[Optional["Sport"]] = relationship("Sport")
