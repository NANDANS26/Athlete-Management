"""
Athlete Management Platform - Contract Management Models
"""

from datetime import datetime, timezone
from typing import Optional, List
import uuid
from sqlalchemy import String, Integer, Float, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from backend.app.database.base import Base, TimestampMixin


class Contract(Base, TimestampMixin):
    __tablename__ = "contracts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    recruiter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("recruiter_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    contract_type: Mapped[str] = mapped_column(String(50), default="professional", nullable=False)  # professional, scholarship, endorsement
    status: Mapped[str] = mapped_column(String(30), default="draft", nullable=False, index=True)  # draft, sent, negotiating, accepted, rejected, cancelled
    salary: Mapped[float] = mapped_column(Float, default=50000.0, nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="USD", nullable=False)
    duration_months: Mapped[int] = mapped_column(Integer, default=24, nullable=False)
    bonuses_included: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    terms_text: Mapped[Optional[str]] = mapped_column(String(2000), nullable=True)

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
    recruiter: Mapped["RecruiterProfile"] = relationship("RecruiterProfile")
    events: Mapped[List["ContractEvent"]] = relationship("ContractEvent", back_populates="contract", cascade="all, delete-orphan")


class ContractEvent(Base):
    __tablename__ = "contract_events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    contract_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("contracts.id", ondelete="CASCADE"), nullable=False, index=True)
    actor_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False)  # created, status_change, terms_update
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    contract: Mapped["Contract"] = relationship("Contract", back_populates="events")
