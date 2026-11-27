"""
Athlete Management Platform - Athlete Analytics & Data Intelligence API
Exposes longitudinal performance, ACWR workload progression, empirical peer percentiles,
deterministic insights, data quality audits, and data lineage.
Enforces strict athlete consent boundaries and recruiter access controls.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any, List
import uuid
from fastapi import APIRouter, Depends, Query, Path, status
from sqlalchemy.orm import Session
from sqlalchemy import select, or_

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.scouting import AthleteRecruiterAccess
from backend.app.database.models.analytics import DataQualityRejection
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException, BadRequestException
from backend.app.core.authorization import verify_coach_athlete_roster_access, log_audit_event
from backend.app.analytics.quality import DataQualityFramework
from backend.app.analytics.longitudinal import LongitudinalAnalyticsService
from backend.app.analytics.benchmarks import BenchmarkEngine
from backend.app.analytics.insights import InsightsEngine
from backend.app.analytics.lineage import DataLineageService
from backend.app.integrations.workload import WorkloadEngine

router = APIRouter(prefix="/analytics", tags=["Sports Analytics & Data Intelligence"])


# --- Authorization & Consent Verification ---

def verify_athlete_access(
    db: Session,
    current_user: User,
    athlete_id: uuid.UUID,
    is_sensitive_health: bool = False,
) -> AthleteProfile:
    """
    Enforce athlete ownership, coach permissions, and recruiter consent boundaries.
    Prohibits unauthorized recruiters from accessing athlete private health analytics.
    """
    athlete = db.get(AthleteProfile, athlete_id)
    if not athlete:
        raise NotFoundException(f"Athlete with ID {athlete_id} not found.")

    # 1. Athlete self-access
    if athlete.user_id == current_user.id:
        return athlete

    # 2. Check administrative and coach roles
    user_roles = [r.lower() for r in current_user.role_names] if hasattr(current_user, "role_names") else []
    if "admin" in user_roles:
        log_audit_event(
            db=db,
            actor_user_id=current_user.id,
            action="ADMIN_INSPECT_ATHLETE_ANALYTICS",
            resource_type="analytics",
            resource_id=str(athlete_id),
            metadata_={"admin_email": current_user.email},
        )
        return athlete

    if "coach" in user_roles:
        is_assigned = verify_coach_athlete_roster_access(
            db=db,
            coach_user_id=current_user.id,
            athlete_user_id=athlete.user_id,
        )
        if not is_assigned:
            raise ForbiddenException(
                "Access denied: Coach does not have an active roster assignment for this athlete. "
                "Cross-team and unassigned athlete inspection is prohibited."
            )
        if is_sensitive_health:
            raise ForbiddenException(
                "Access denied: Raw physiological recovery and health telemetry are private by default "
                "and restricted from coach view."
            )
        return athlete

    # 3. Recruiter consent check
    if "recruiter" in user_roles:
        recruiter_profile = db.scalars(
            select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)
        ).first()

        if not recruiter_profile:
            raise ForbiddenException("Recruiter profile not registered.")

        # Check explicit athlete consent (approved and unexpired)
        access_grant = db.scalars(
            select(AthleteRecruiterAccess).where(
                AthleteRecruiterAccess.athlete_id == athlete_id,
                AthleteRecruiterAccess.recruiter_id == recruiter_profile.id,
                AthleteRecruiterAccess.status == "approved",
                or_(
                    AthleteRecruiterAccess.expires_at.is_(None),
                    AthleteRecruiterAccess.expires_at > datetime.now(timezone.utc),
                ),
            )
        ).first()

        if not access_grant:
            raise ForbiddenException(
                "Access denied: This athlete has not granted approved scouting access to your recruiter account."
            )

        # Sensitive health telemetry check (HR, recovery scores, sleep)
        grant_scope = getattr(access_grant, "scope", getattr(access_grant, "access_scope", "basic"))
        if is_sensitive_health and grant_scope != "full_health":
            raise ForbiddenException(
                "Access denied: Raw physiological recovery and health telemetry are private by default "
                "and restricted from recruiter access."
            )

        return athlete

    raise ForbiddenException("Unauthorized to access this athlete's analytics.")


# --- Endpoints ---

@router.get("/athletes/{athlete_id}/overview")
def get_athlete_analytics_overview(
    athlete_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Holistic athlete intelligence summary: personal bests, training consistency, and ACWR."""
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=False)

    pbs = LongitudinalAnalyticsService.get_personal_bests(db, athlete.id)
    workload = LongitudinalAnalyticsService.get_longitudinal_workload_trends(db, athlete.id, days=30)
    acwr = WorkloadEngine.calculate_acwr_for_athlete(db, athlete.id)
    quality = DataQualityFramework.audit_athlete_data_quality(db, athlete.id)

    return {
        "athlete_id": str(athlete.id),
        "athlete_name": athlete.user.full_name if athlete.user else "Athlete",
        "personal_bests": pbs,
        "training_consistency_30d_pct": workload["training_consistency_pct"],
        "total_active_days_30d": workload["active_days_count"],
        "total_distance_km_30d": workload["total_distance_km"],
        "acwr_workload": acwr,
        "data_quality_score": quality["overall_quality_score_pct"],
        "quality_state": quality["quality_state"],
    }


@router.get("/athletes/{athlete_id}/performance")
def get_athlete_performance_analytics(
    athlete_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Personal record progressions and test histories."""
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=False)
    pbs = LongitudinalAnalyticsService.get_personal_bests(db, athlete.id)
    return {
        "athlete_id": str(athlete.id),
        "personal_bests": pbs,
        "total_tracked_tests": len(pbs),
    }


@router.get("/athletes/{athlete_id}/workload")
def get_athlete_workload_analytics(
    athlete_id: uuid.UUID = Path(...),
    days: int = Query(30, ge=7, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Longitudinal volume, duration, and period-over-period comparison."""
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=False)
    trends = LongitudinalAnalyticsService.get_longitudinal_workload_trends(db, athlete.id, days=days)
    comparison = LongitudinalAnalyticsService.get_period_comparison(db, athlete.id, period_days=min(days // 2, 14))
    acwr = WorkloadEngine.calculate_acwr_for_athlete(db, athlete.id)

    return {
        "athlete_id": str(athlete.id),
        "trends": trends,
        "period_comparison": comparison,
        "acwr_status": acwr,
    }


@router.get("/athletes/{athlete_id}/recovery")
def get_athlete_recovery_analytics(
    athlete_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Physiological recovery, sleep, and heart-rate analytics.
    Restricted: Requires explicit approved full_health consent for recruiters.
    """
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=True)
    return {
        "athlete_id": str(athlete.id),
        "status": "authorized",
        "sleep_hours_baseline": athlete.sleep_hours,
        "resting_heart_rate_baseline": athlete.resting_heart_rate,
        "privacy_notice": "Health and recovery metrics are strictly protected under athlete consent governance.",
    }


@router.get("/athletes/{athlete_id}/data-quality")
def get_athlete_data_quality_report(
    athlete_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Detailed audit of telemetry quality, staleness, and rejected records."""
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=False)
    return DataQualityFramework.audit_athlete_data_quality(db, athlete.id)


@router.get("/athletes/{athlete_id}/data-quality/rejections/{rejection_id}/raw")
def get_raw_rejection_payload(
    athlete_id: uuid.UUID = Path(...),
    rejection_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Privileged endpoint for inspecting a scrubbed rejected vendor payload.
    Strictly restricted to the athlete owner and platform administrators.
    Recruiters and coaches are prohibited from accessing raw payloads.
    """
    athlete = db.get(AthleteProfile, athlete_id)
    if not athlete:
        raise NotFoundException(f"Athlete with ID {athlete_id} not found.")

    user_roles = [r.lower() for r in current_user.role_names] if hasattr(current_user, "role_names") else []

    is_owner = (athlete.user_id == current_user.id)
    is_admin = ("admin" in user_roles)

    if not (is_owner or is_admin):
        raise ForbiddenException(
            "Access denied: Raw rejected vendor payloads are restricted to the athlete owner "
            "and platform administrators for diagnostic debugging."
        )

    if is_admin:
        log_audit_event(
            db=db,
            actor_user_id=current_user.id,
            action="ADMIN_INSPECT_RAW_REJECTED_PAYLOAD",
            resource_type="data_quality_rejection",
            resource_id=str(rejection_id),
            metadata_={"admin_email": current_user.email, "athlete_id": str(athlete_id)},
        )

    rejection = db.scalars(
        select(DataQualityRejection).where(
            DataQualityRejection.id == rejection_id,
            DataQualityRejection.athlete_id == athlete_id,
        )
    ).first()

    if not rejection:
        raise NotFoundException(f"Rejection record {rejection_id} not found for this athlete.")

    return {
        "id": str(rejection.id),
        "athlete_id": str(rejection.athlete_id),
        "provider": rejection.provider,
        "record_type": rejection.record_type,
        "reason": rejection.reason,
        "rejected_at": rejection.rejected_at.isoformat(),
        "raw_payload": rejection.raw_payload,
    }


@router.get("/athletes/{athlete_id}/benchmarks")
def get_athlete_benchmarks(
    athlete_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Empirical cohort percentiles.
    Enforces minimum sample size threshold (N >= 10) to suppress biased rankings.
    """
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=False)
    return {
        "athlete_id": str(athlete.id),
        "benchmarks": BenchmarkEngine.calculate_athlete_percentiles(db, athlete.id),
    }


@router.get("/athletes/{athlete_id}/insights")
def get_athlete_insights(
    athlete_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Deterministic, rule-based sports science insights with non-causal disclaimers."""
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=False)
    insights = InsightsEngine.generate_and_persist_insights(db, athlete.id)
    return {
        "athlete_id": str(athlete.id),
        "insights": insights,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/athletes/{athlete_id}/lineage")
def get_athlete_data_lineage(
    athlete_id: uuid.UUID = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Complete provenance and source data lineage for all athlete metrics."""
    athlete = verify_athlete_access(db, current_user, athlete_id, is_sensitive_health=False)
    return DataLineageService.get_athlete_data_lineage(db, athlete.id)
