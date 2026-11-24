"""
Athlete Management Platform - Scouting, Recruiter Inquiries, and Consent Models
"""

from datetime import datetime, timezone
from typing import Optional, List, Any
import uuid
from sqlalchemy import String, Integer, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from backend.app.database.base import Base, TimestampMixin


class ScoutingShortlist(Base, TimestampMixin):
    __tablename__ = "scouting_shortlists"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    recruiter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("recruiter_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    items: Mapped[List["ScoutingShortlistItem"]] = relationship("ScoutingShortlistItem", back_populates="shortlist", cascade="all, delete-orphan")


class ScoutingShortlistItem(Base):
    __tablename__ = "scouting_shortlist_items"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    shortlist_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("scouting_shortlists.id", ondelete="CASCADE"), nullable=False, index=True)
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    notes: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    __table_args__ = (
        UniqueConstraint("shortlist_id", "athlete_id", name="uq_shortlist_athlete"),
    )

    shortlist: Mapped["ScoutingShortlist"] = relationship("ScoutingShortlist", back_populates="items")
    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")


class AthleteRecruiterAccess(Base, TimestampMixin):
    """
    Consent & Access Control Table.
    Enforces Rule 7: Never allow recruiters unrestricted access to athlete health data.
    """
    __tablename__ = "athlete_recruiter_access"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    recruiter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("recruiter_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    scope: Mapped[str] = mapped_column(String(50), default="basic", nullable=False)  # basic, performance, medical, full
    status: Mapped[str] = mapped_column(String(30), default="requested", nullable=False, index=True)  # requested, approved, rejected, revoked, expired
    granted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    revoked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("athlete_id", "recruiter_id", "scope", name="uq_athlete_recruiter_scope"),
    )

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
    recruiter: Mapped["RecruiterProfile"] = relationship("RecruiterProfile")


class RecruitmentInquiry(Base, TimestampMixin):
    __tablename__ = "recruitment_inquiries"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    recruiter_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("recruiter_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    athlete_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("athlete_profiles.id", ondelete="CASCADE"), nullable=False, index=True)
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    message: Mapped[str] = mapped_column(String(2000), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="sent", nullable=False)  # sent, viewed, replied, closed

    athlete: Mapped["AthleteProfile"] = relationship("AthleteProfile")
    recruiter: Mapped["RecruiterProfile"] = relationship("RecruiterProfile")
