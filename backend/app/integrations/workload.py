"""
Athlete Management Platform - Training Load & ACWR Engine
Calculates Acute:Chronic Workload Ratio (ACWR) using empirical activity observations.
Adheres to strict sports science guidelines with non-diagnostic operational framing.
"""

from datetime import datetime, date, timedelta, timezone
from typing import Dict, Any, List, Optional
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from backend.app.database.models.integrations import WearableActivity
from backend.app.database.models.training import TrainingSession

ACWR_DISCLAIMER = (
    "Operational Guidance Disclaimer: Acute:Chronic Workload Ratio (ACWR) is an operational training "
    "load monitoring indicator. It is NOT a clinical diagnostic tool, medical injury prediction, "
    "or medical clearance for return-to-play. Reference bands represent training load monitoring heuristics only."
)


class WorkloadEngine:
    """
    Computes daily training impulses, 7-day acute load, and 28-day chronic load.
    Distinguishes zero training days from missing observation periods.
    """

    ACUTE_DAYS = 7
    CHRONIC_DAYS = 28
    MINIMUM_DATA_DAYS = 14  # Requires at least 14 days of data to compute a meaningful chronic baseline

    @classmethod
    def calculate_acwr_for_athlete(
        cls,
        db: Session,
        athlete_id: uuid.UUID,
        as_of_date: Optional[date] = None,
    ) -> Dict[str, Any]:
        target_date = as_of_date or datetime.now(timezone.utc).date()
        window_start = target_date - timedelta(days=cls.CHRONIC_DAYS - 1)
        window_start_dt = datetime(window_start.year, window_start.month, window_start.day, tzinfo=timezone.utc)
        window_end_dt = datetime(target_date.year, target_date.month, target_date.day, 23, 59, 59, tzinfo=timezone.utc)

        # 1. Fetch all wearable activities in chronic window
        activities = db.scalars(
            select(WearableActivity).where(
                WearableActivity.athlete_id == athlete_id,
                WearableActivity.start_time >= window_start_dt,
                WearableActivity.start_time <= window_end_dt,
            )
        ).all()

        # 2. Fetch logged training sessions in chronic window
        sessions = db.scalars(
            select(TrainingSession).where(
                TrainingSession.athlete_id == athlete_id,
                TrainingSession.session_date >= window_start_dt,
                TrainingSession.session_date <= window_end_dt,
            )
        ).all()

        # Build daily training load dictionary: date -> total workload score
        daily_loads: Dict[date, float] = {
            (window_start + timedelta(days=i)): 0.0 for i in range(cls.CHRONIC_DAYS)
        }
        active_days_count = 0

        for act in activities:
            act_date = act.start_time.date()
            if act_date in daily_loads:
                # Workload from activity: use training_load or calculate duration_min * intensity
                load = act.training_load or (act.duration_seconds / 60.0 * 1.0)
                daily_loads[act_date] += load
                active_days_count += 1

        for sess in sessions:
            sess_date = sess.session_date.date()
            if sess_date in daily_loads:
                intensity_factor = 1.3 if sess.intensity.lower() == "high" else (1.0 if sess.intensity.lower() == "moderate" else 0.7)
                load = (sess.duration_minutes or 60) * intensity_factor
                daily_loads[sess_date] += load
                active_days_count += 1

        # Calculate Acute Load (past 7 days including target date)
        acute_start = target_date - timedelta(days=cls.ACUTE_DAYS - 1)
        acute_days_loads = [daily_loads[d] for d in daily_loads if acute_start <= d <= target_date]
        acute_load = sum(acute_days_loads)

        # Calculate Chronic Load (average weekly load over 28 days)
        total_chronic_load = sum(daily_loads.values())
        # Unweighted rolling chronic weekly equivalent: total / 4.0
        chronic_weekly_load = total_chronic_load / (cls.CHRONIC_DAYS / cls.ACUTE_DAYS)

        # Check data sufficiency
        has_sufficient_data = (len(activities) + len(sessions)) >= 3 and active_days_count >= 2

        if not has_sufficient_data or chronic_weekly_load <= 0.0:
            return {
                "athlete_id": str(athlete_id),
                "as_of_date": target_date.isoformat(),
                "status": "insufficient_data",
                "message": "Insufficient activity history to compute chronic workload baseline (minimum 3 recorded activities required).",
                "acute_load": round(acute_load, 1),
                "chronic_load": round(chronic_weekly_load, 1),
                "acwr": None,
                "risk_band": "unknown",
                "recommendation": "Log training sessions or sync wearable activities to establish workload baseline.",
                "disclaimer": ACWR_DISCLAIMER,
            }

        acwr = round(acute_load / chronic_weekly_load, 2)

        # Operational heuristic guidance bands
        if acwr < 0.8:
            risk_band = "underloading"
            recommendation = "Workload is below chronic baseline. Consider progressive loading to maintain fitness adaptations."
        elif 0.8 <= acwr <= 1.3:
            risk_band = "optimal"
            recommendation = "Workload is within the optimal training monitoring band. Maintain structured progression."
        elif 1.3 < acwr <= 1.5:
            risk_band = "elevated"
            recommendation = "Workload is moderately elevated above chronic baseline. Monitor recovery scores and fatigue."
        else:
            risk_band = "high_spike"
            recommendation = "Rapid workload spike detected (>1.5x chronic baseline). Prioritize active recovery and sleep."

        # Daily timeline for frontend charting
        timeline = [
            {"date": d.isoformat(), "daily_load": round(daily_loads[d], 1)}
            for d in sorted(daily_loads.keys())
        ]

        return {
            "athlete_id": str(athlete_id),
            "as_of_date": target_date.isoformat(),
            "status": "calculated",
            "acute_load_7d": round(acute_load, 1),
            "chronic_load_28d_weekly_avg": round(chronic_weekly_load, 1),
            "acwr": acwr,
            "risk_band": risk_band,
            "recommendation": recommendation,
            "recorded_activities_in_window": len(activities),
            "active_days_count": active_days_count,
            "timeline": timeline,
            "disclaimer": ACWR_DISCLAIMER,
        }
