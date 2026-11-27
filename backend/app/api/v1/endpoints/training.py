"""
Athlete Management Platform - Training & Workouts API
Endpoints for training plans, scheduled sessions, workout logging, and load metrics.
"""

from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, func, or_

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.scouting import AthleteRecruiterAccess
from backend.app.database.models.training import (
    TrainingPlan,
    TrainingPlanDay,
    TrainingSession,
    TrainingExercise,
    ExerciseCatalog,
)
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException

router = APIRouter(prefix="/training", tags=["Training & Workouts"])


def check_training_access(athlete_id: uuid.UUID, current_user: User, db: Session) -> None:
    if "admin" in current_user.role_names:
        return

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if profile and profile.id == athlete_id:
        return

    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter:
        raise ForbiddenException("Unauthorized: You do not have permission to access this athlete's training data")

    consent = db.scalars(
        select(AthleteRecruiterAccess).where(
            AthleteRecruiterAccess.athlete_id == athlete_id,
            AthleteRecruiterAccess.recruiter_id == recruiter.id,
            AthleteRecruiterAccess.status == "approved",
            or_(
                AthleteRecruiterAccess.expires_at.is_(None),
                AthleteRecruiterAccess.expires_at > datetime.now(timezone.utc),
            ),
        )
    ).first()
    if not consent or consent.scope not in ("full", "training"):
        raise ForbiddenException("Consent required: You do not have active approved consent to view this athlete's training data")


# --- Schemas ---

class TrainingPlanCreate(BaseModel):
    title: str
    description: Optional[str] = None
    sport: Optional[str] = None
    goal: Optional[str] = None
    duration_weeks: Optional[int] = 4


class TrainingSessionCreate(BaseModel):
    plan_id: Optional[uuid.UUID] = None
    session_date: Optional[datetime] = None
    scheduled_at: Optional[datetime] = None  # Frontend alias
    focus: str = "Strength & Conditioning"
    intensity: Optional[str] = "Moderate"
    duration_minutes: Optional[int] = 60
    notes: Optional[str] = None


class TrainingSessionComplete(BaseModel):
    rpe: Optional[int] = Field(None, ge=1, le=10)
    duration_minutes: Optional[int] = None
    notes: Optional[str] = None
    athlete_feedback: Optional[str] = None


# --- Endpoints ---

@router.post("/plans", status_code=status.HTTP_201_CREATED)
def create_training_plan(
    payload: TrainingPlanCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    plan = TrainingPlan(
        athlete_id=profile.id,
        title=payload.title,
        description=payload.description,
        sport=payload.sport or profile.sport,
        goal=payload.goal,
        duration_weeks=payload.duration_weeks or 4,
        is_active=True,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)

    return {
        "id": str(plan.id),
        "title": plan.title,
        "description": plan.description,
        "sport": plan.sport,
        "goal": plan.goal,
        "durationWeeks": plan.duration_weeks,
        "isActive": plan.is_active,
    }


@router.get("/plans")
def list_training_plans(
    athlete_id: Optional[uuid.UUID] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not athlete_id:
        profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
        if not profile:
            return []
        athlete_id = profile.id
    else:
        check_training_access(athlete_id, current_user, db)

    plans = db.scalars(
        select(TrainingPlan).where(TrainingPlan.athlete_id == athlete_id).order_by(desc(TrainingPlan.created_at))
    ).all()

    return [
        {
            "id": str(p.id),
            "title": p.title,
            "description": p.description,
            "sport": p.sport,
            "goal": p.goal,
            "durationWeeks": p.duration_weeks,
            "isActive": p.is_active,
            "createdAt": p.created_at.isoformat(),
        }
        for p in plans
    ]


@router.get("/plans/{plan_id}")
def get_training_plan(
    plan_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    plan = db.get(TrainingPlan, plan_id)
    if not plan:
        raise NotFoundException("Training plan not found")

    check_training_access(plan.athlete_id, current_user, db)

    days = db.scalars(
        select(TrainingPlanDay).where(TrainingPlanDay.plan_id == plan.id).order_by(TrainingPlanDay.day_index)
    ).all()

    return {
        "id": str(plan.id),
        "title": plan.title,
        "description": plan.description,
        "sport": plan.sport,
        "goal": plan.goal,
        "durationWeeks": plan.duration_weeks,
        "isActive": plan.is_active,
        "days": [
            {
                "id": str(d.id),
                "dayName": d.day_name,
                "dayIndex": d.day_index,
                "focus": d.focus,
                "intensity": d.intensity,
            }
            for d in days
        ],
    }


@router.post("/sessions", status_code=status.HTTP_201_CREATED)
def schedule_or_log_session(
    payload: TrainingSessionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    session_date = payload.session_date or payload.scheduled_at or datetime.now(timezone.utc)
    s = TrainingSession(
        athlete_id=profile.id,
        plan_id=payload.plan_id,
        session_date=session_date,
        focus=payload.focus,
        intensity=payload.intensity or "Moderate",
        duration_minutes=payload.duration_minutes or 60,
        status="planned",
        athlete_feedback=payload.notes,
    )
    db.add(s)
    db.commit()
    db.refresh(s)

    return {
        "id": str(s.id),
        "sessionDate": s.session_date.isoformat(),
        "scheduledAt": s.session_date.isoformat(),
        "focus": s.focus,
        "intensity": s.intensity,
        "durationMinutes": s.duration_minutes,
        "status": s.status,
    }


@router.get("/sessions")
def list_training_sessions(
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return []

    sessions = db.scalars(
        select(TrainingSession)
        .where(TrainingSession.athlete_id == profile.id)
        .order_by(desc(TrainingSession.session_date))
        .limit(limit)
    ).all()

    return [
        {
            "id": str(s.id),
            "planId": str(s.plan_id) if s.plan_id else None,
            "sessionDate": s.session_date.isoformat(),
            "scheduledAt": s.session_date.isoformat(),
            "focus": s.focus,
            "intensity": s.intensity,
            "durationMinutes": s.duration_minutes,
            "status": s.status,
            "completedAt": s.completed_at.isoformat() if s.completed_at else None,
            "athleteFeedback": s.athlete_feedback,
        }
        for s in sessions
    ]


@router.post("/sessions/{session_id}/complete")
def complete_training_session(
    session_id: uuid.UUID,
    payload: TrainingSessionComplete,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = db.get(TrainingSession, session_id)
    if not s:
        raise NotFoundException("Training session not found")

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile or s.athlete_id != profile.id:
        raise ForbiddenException("Unauthorized to modify this session")

    s.completed_at = datetime.now(timezone.utc)
    s.status = "completed"
    if payload.duration_minutes is not None:
        s.duration_minutes = payload.duration_minutes
    if payload.athlete_feedback or payload.notes:
        s.athlete_feedback = payload.athlete_feedback or payload.notes

    db.commit()
    db.refresh(s)

    # Compute Foster Session Load: duration * (rpe if provided else 5)
    rpe_val = payload.rpe or 5
    load_score = float(s.duration_minutes * rpe_val)

    return {
        "id": str(s.id),
        "status": s.status,
        "completedAt": s.completed_at.isoformat(),
        "durationMinutes": s.duration_minutes,
        "loadScore": load_score,
    }


@router.get("/summary")
def get_training_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return {
            "totalSessions": 0,
            "completedSessions": 0,
            "weeklyMinutes": 0,
            "compliancePercentage": 0.0,
            "recentSessions": [],
        }

    sessions = db.scalars(
        select(TrainingSession)
        .where(TrainingSession.athlete_id == profile.id)
        .order_by(desc(TrainingSession.session_date))
    ).all()

    total = len(sessions)
    completed = [s for s in sessions if s.status == "completed"]
    total_minutes = sum(s.duration_minutes for s in completed)
    compliance = (len(completed) / total * 100) if total > 0 else 0.0

    return {
        "totalSessions": total,
        "completedSessions": len(completed),
        "totalMinutes": total_minutes,
        "compliancePercentage": round(compliance, 1),
        "recentSessions": [
            {
                "id": str(s.id),
                "date": s.session_date.isoformat(),
                "duration": s.duration_minutes,
                "focus": s.focus,
                "status": s.status,
            }
            for s in sessions[:5]
        ],
    }
