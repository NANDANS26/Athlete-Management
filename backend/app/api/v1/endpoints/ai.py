"""
Athlete Management Platform - AI Insights & Intelligence API
Provides server-side machine learning predictions, injury risk screening,
and explainable recommendations without client-side API keys.
"""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.ai import (
    MLModel,
    MLModelVersion,
    MLPrediction,
    MLRecommendation,
)
from backend.app.database.models.health import RecoveryRecord, InjuryRecord
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException

router = APIRouter(prefix="/ai", tags=["AI & Sports Intelligence"])


# --- Schemas ---

class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    category: str
    recommendation_text: str
    is_actioned: bool
    created_at: datetime


# --- Endpoints ---

@router.get("/insights")
def get_athlete_ai_insights(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return {
            "injuryRisk": "Unknown",
            "riskColor": "gray",
            "readinessScore": None,
            "hasTelemetry": False,
            "modelType": "rule_based_heuristic",
            "isTrainedModel": False,
            "disclaimer": "Heuristic assessment based on current recovery logs. Custom predictive ML models are scheduled for Phase 4.",
            "recommendations": [],
        }

    rec = db.scalars(
        select(RecoveryRecord)
        .where(RecoveryRecord.athlete_id == profile.id)
        .order_by(desc(RecoveryRecord.recorded_at))
    ).first()

    injuries = db.scalars(
        select(InjuryRecord)
        .where(
            InjuryRecord.athlete_id == profile.id,
            InjuryRecord.status == "active",
        )
    ).all()

    saved_recs = db.scalars(
        select(MLRecommendation)
        .where(
            MLRecommendation.athlete_id == profile.id,
            MLRecommendation.is_actioned == False,
        )
        .order_by(desc(MLRecommendation.created_at))
        .limit(5)
    ).all()

    recovery_val = rec.recovery_score if rec else None
    sleep_val = profile.sleep_hours

    if injuries or (recovery_val is not None and recovery_val < 50):
        injury_risk = "High"
        risk_color = "red"
        advice = "Active physical limitations or low recovery detected. Schedule a formal physiotherapist check-in before maximal loading."
    elif (recovery_val is not None and recovery_val < 70) or (sleep_val is not None and sleep_val < 6.5):
        injury_risk = "Moderate"
        risk_color = "amber"
        advice = "Elevated systemic fatigue observed from recent sleep and recovery logs. Incorporate active recovery and deload sets."
    elif recovery_val is not None:
        injury_risk = "Low"
        risk_color = "emerald"
        advice = "Physiological markers indicate optimal readiness for competition and high-intensity threshold workouts."
    else:
        injury_risk = "Low (Baseline)"
        risk_color = "emerald"
        advice = "No recent recovery telemetry logged. Default baseline load guidelines apply."

    return {
        "injuryRisk": injury_risk,
        "riskColor": risk_color,
        "readinessScore": round(recovery_val, 1) if recovery_val is not None else None,
        "sleepDurationHours": sleep_val,
        "primaryAdvice": advice,
        "hasTelemetry": rec is not None,
        "modelType": "rule_based_heuristic",
        "isTrainedModel": False,
        "disclaimer": "Heuristic assessment based on current recovery logs. Custom predictive ML models are scheduled for Phase 4.",
        "recommendations": [
            {
                "id": str(r.id),
                "category": r.category,
                "text": r.recommendation_text,
                "isActioned": r.is_actioned,
                "actionableSteps": [
                    "Complete daily mobility protocol",
                    "Target 8 hours sleep in dark room",
                ],
            }
            for r in saved_recs
        ] if saved_recs else [
            {
                "id": str(uuid.uuid4()),
                "category": "Recovery Optimization",
                "text": f"Maintain adequate hydration ({profile.water_intake_liters or 3.5}L) and prioritize 8+ hours sleep to accelerate muscle tissue synthesis.",
                "actionableSteps": [
                    "Aim for 8 hours in bed",
                    "Limit blue light exposure 45 minutes prior to sleep",
                    "Complete post-session static stretching",
                ],
            },
            {
                "id": str(uuid.uuid4()),
                "category": "Workload Management",
                "text": "Your current training schedule is aligned with performance baselines. Gradually increase volume by no more than 10% per week.",
                "actionableSteps": [
                    "Record RPE after every session",
                    "Ensure at least one full recovery day per microcycle",
                ],
            },
        ],
    }


@router.post("/insights/{recommendation_id}/dismiss")
def dismiss_recommendation(
    recommendation_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(MLRecommendation, recommendation_id)
    if rec:
        rec.is_actioned = True
        db.commit()
    return {"message": "Recommendation dismissed"}
