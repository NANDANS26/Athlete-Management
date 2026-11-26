"""
Athlete Management Platform - AI Insights & Machine Learning Intelligence API
Provides custom machine learning predictions, explainable insights,
and model registry information with strict role-based consent enforcement.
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
from backend.app.core.exceptions import NotFoundException, ForbiddenException
from backend.app.api.v1.endpoints.performance import check_athlete_access
from backend.ml.inference.service import inference_service

router = APIRouter(prefix="/ai", tags=["AI & Sports Intelligence"])


# --- Schemas ---

class PredictRequest(BaseModel):
    athlete_id: uuid.UUID
    metric_code: str = Field(default="SPRINT_40YD")
    custom_input: Optional[Dict[str, Any]] = None


class RecommendationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    category: str
    recommendation_text: str
    is_actioned: bool
    created_at: datetime


# --- Endpoints ---

@router.get("/models")
def get_registered_ml_models(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all registered machine learning models, active versions, and evaluation metrics."""
    inference_service.load_model(db)
    models = db.scalars(select(MLModel).order_by(MLModel.name)).all()
    results = []
    for m in models:
        active_ver = db.scalars(
            select(MLModelVersion)
            .where(MLModelVersion.model_id == m.id, MLModelVersion.is_active == True)
            .order_by(desc(MLModelVersion.trained_at))
        ).first()

        results.append({
            "id": m.id,
            "name": m.name,
            "task_type": m.task_type,
            "description": m.description,
            "active_version": {
                "id": str(active_ver.id) if active_ver else None,
                "version_tag": active_ver.version_tag if active_ver else None,
                "trained_at": active_ver.trained_at.isoformat() if active_ver else None,
                "evaluation_metrics": active_ver.evaluation_metrics if active_ver else None,
            } if active_ver else None
        })
    return {"models": results}


@router.post("/predict")
def run_model_prediction(
    req: PredictRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Run personalized ML inference for an athlete.
    Requires athlete ownership or active approved recruiter consent.
    """
    check_athlete_access(req.athlete_id, current_user, db)
    result = inference_service.predict(
        athlete_id=req.athlete_id,
        db=db,
        target_metric_code=req.metric_code,
        custom_input=req.custom_input,
    )
    return result


@router.get("/insights")
def get_athlete_ai_insights(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns AI insights, health screening, and the latest custom ML model forecast
    for the currently authenticated athlete.
    """
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return {
            "injuryRisk": "Unknown",
            "riskColor": "gray",
            "readinessScore": None,
            "hasTelemetry": False,
            "modelType": "rule_based_heuristic",
            "isTrainedModel": False,
            "mlForecast": None,
            "disclaimer": "Heuristic assessment based on current recovery logs. Trajectory forecasting is powered by registered SprintTrajectoryForecaster v1.0.0.",
            "recommendations": [],
        }

    return _build_athlete_insights_payload(profile, db)


@router.get("/insights/{athlete_id}")
def get_athlete_insights_by_id(
    athlete_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns AI insights for a specific athlete.
    Requires athlete ownership or active approved recruiter consent.
    """
    check_athlete_access(athlete_id, current_user, db)
    profile = db.get(AthleteProfile, athlete_id)
    if not profile:
        raise NotFoundException(f"Athlete with ID {athlete_id} not found")

    return _build_athlete_insights_payload(profile, db)


@router.get("/readiness/{athlete_id}")
def get_athlete_readiness(
    athlete_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Returns training readiness assessment for an athlete.
    Requires athlete ownership or active approved recruiter consent.
    """
    check_athlete_access(athlete_id, current_user, db)
    profile = db.get(AthleteProfile, athlete_id)
    if not profile:
        raise NotFoundException(f"Athlete with ID {athlete_id} not found")

    rec = db.scalars(
        select(RecoveryRecord)
        .where(RecoveryRecord.athlete_id == athlete_id)
        .order_by(desc(RecoveryRecord.recorded_at))
    ).first()

    recovery_val = rec.recovery_score if rec else None
    state = "Optimal" if recovery_val and recovery_val >= 70 else ("Fatigued" if recovery_val and recovery_val >= 50 else "Rest Recommended")
    if recovery_val is None:
        state = "Baseline Loading (No Telemetry)"

    return {
        "athlete_id": str(athlete_id),
        "readiness_score": recovery_val,
        "readiness_state": state,
        "recorded_at": rec.recorded_at.isoformat() if rec else None,
        "has_telemetry": rec is not None,
    }


def _build_athlete_insights_payload(profile: AthleteProfile, db: Session) -> Dict[str, Any]:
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

    # Query latest ML prediction from database
    latest_pred = db.scalars(
        select(MLPrediction)
        .where(MLPrediction.athlete_id == profile.id)
        .order_by(desc(MLPrediction.created_at))
    ).first()

    ml_forecast = None
    if latest_pred:
        exp = latest_pred.explanation_json or {}
        ml_forecast = {
            "predictionId": str(latest_pred.id),
            "predictionType": latest_pred.prediction_type,
            "predictedValue": latest_pred.predicted_value,
            "confidenceScore": latest_pred.confidence_score,
            "confidenceInterval": exp.get("confidence_interval_90"),
            "conformalMarginS": exp.get("conformal_margin_s"),
            "nominalCoverage": exp.get("nominal_coverage", 0.90),
            "predictionStrategy": exp.get("prediction_strategy", "cold_start_demographic_tree"),
            "calibrationMethod": exp.get("calibration_method", "split_conformal_stratified"),
            "trialSequence": exp.get("trial_sequence", 1),
            "experimentalDesignation": "EXPERIMENTAL_BENCHMARK_PROTOTYPE",
            "explanation": exp,
            "createdAt": latest_pred.created_at.isoformat(),
        }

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
        "modelName": "SprintTrajectoryForecaster",
        "modelVersion": inference_service._version_tag,
        "experimentalDesignation": "EXPERIMENTAL_BENCHMARK_PROTOTYPE",
        "mlForecast": ml_forecast,
        "disclaimer": "Heuristic assessment based on current recovery logs. Trajectory forecasting is powered by registered SprintTrajectoryForecaster.",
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
