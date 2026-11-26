"""
Athlete Management Platform - Longitudinal Intelligence Service
Aggregates historical trends, personal bests, training consistency, and period-over-period comparisons.
"""

from datetime import datetime, timezone, timedelta, date
from typing import Dict, Any, List, Optional
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import select, func, desc

from backend.app.database.models.performance import PerformanceRecord, PerformanceTest
from backend.app.database.models.integrations import WearableActivity
from backend.app.database.models.health import RecoveryRecord
from backend.app.database.models.training import TrainingSession


class LongitudinalAnalyticsService:

    @classmethod
    def get_personal_bests(cls, db: Session, athlete_id: uuid.UUID) -> List[Dict[str, Any]]:
        """Retrieve verified personal bests with historical progression dates."""
        records = db.scalars(
            select(PerformanceRecord)
            .where(PerformanceRecord.athlete_id == athlete_id)
            .order_by(PerformanceRecord.test_name, PerformanceRecord.test_date.desc())
        ).all()

        pb_map: Dict[str, Dict[str, Any]] = {}
        # Test categorization: for sprint/run (lower is better), for jumps/weights (higher is better)
        lower_is_better_keywords = ["sprint", "dash", "time", "run", "split", "agility", "pro_agility"]

        for rec in records:
            test_key = rec.test_name.strip()
            is_lower_better = any(kw in test_key.lower() for kw in lower_is_better_keywords)

            if test_key not in pb_map:
                pb_map[test_key] = {
                    "test_name": test_key,
                    "value": rec.metric_value,
                    "unit": rec.unit,
                    "achieved_at": rec.test_date.strftime("%Y-%m-%d"),
                    "source": rec.source,
                    "verified": rec.verified,
                    "is_lower_better": is_lower_better,
                    "progression_count": 1,
                }
            else:
                curr_best = pb_map[test_key]["value"]
                pb_map[test_key]["progression_count"] += 1
                if (is_lower_better and rec.metric_value < curr_best) or (not is_lower_better and rec.metric_value > curr_best):
                    pb_map[test_key]["value"] = rec.metric_value
                    pb_map[test_key]["achieved_at"] = rec.test_date.strftime("%Y-%m-%d")

        return list(pb_map.values())

    @classmethod
    def get_longitudinal_workload_trends(
        cls,
        db: Session,
        athlete_id: uuid.UUID,
        days: int = 30,
    ) -> Dict[str, Any]:
        """Aggregate training volume, duration, and activity frequency."""
        start_date = datetime.now(timezone.utc) - timedelta(days=days)

        activities = db.scalars(
            select(WearableActivity).where(
                WearableActivity.athlete_id == athlete_id,
                WearableActivity.start_time >= start_date,
            ).order_by(WearableActivity.start_time.asc())
        ).all()

        sessions = db.scalars(
            select(TrainingSession).where(
                TrainingSession.athlete_id == athlete_id,
                TrainingSession.session_date >= start_date,
            ).order_by(TrainingSession.session_date.asc())
        ).all()

        total_duration_minutes = sum(act.duration_seconds // 60 for act in activities) + sum(s.duration_minutes for s in sessions)
        total_distance_km = round(sum((act.distance_meters or 0.0) / 1000.0 for act in activities), 2)
        total_calories = round(sum(act.calories or 0.0 for act in activities), 1)

        # Unique active days
        active_days = set()
        daily_breakdown: Dict[str, Dict[str, Any]] = {}

        for i in range(days):
            d_str = (start_date.date() + timedelta(days=i)).isoformat()
            daily_breakdown[d_str] = {"date": d_str, "duration_minutes": 0, "activities_count": 0, "load": 0.0}

        for act in activities:
            d_str = act.start_time.strftime("%Y-%m-%d")
            active_days.add(d_str)
            if d_str in daily_breakdown:
                daily_breakdown[d_str]["duration_minutes"] += (act.duration_seconds // 60)
                daily_breakdown[d_str]["activities_count"] += 1
                daily_breakdown[d_str]["load"] += (act.training_load or (act.duration_seconds / 60.0))

        for sess in sessions:
            d_str = sess.session_date.strftime("%Y-%m-%d")
            active_days.add(d_str)
            if d_str in daily_breakdown:
                daily_breakdown[d_str]["duration_minutes"] += sess.duration_minutes
                daily_breakdown[d_str]["activities_count"] += 1
                daily_breakdown[d_str]["load"] += sess.duration_minutes

        training_consistency_pct = round((len(active_days) / days) * 100.0, 1)

        return {
            "window_days": days,
            "total_duration_minutes": total_duration_minutes,
            "total_distance_km": total_distance_km,
            "total_calories": total_calories,
            "active_days_count": len(active_days),
            "training_consistency_pct": training_consistency_pct,
            "timeline": list(daily_breakdown.values()),
        }

    @classmethod
    def get_period_comparison(
        cls,
        db: Session,
        athlete_id: uuid.UUID,
        period_days: int = 14,
    ) -> Dict[str, Any]:
        """Period-over-period comparison (e.g. last 14 days vs prior 14 days)."""
        now = datetime.now(timezone.utc)
        curr_start = now - timedelta(days=period_days)
        prior_start = curr_start - timedelta(days=period_days)

        # Current period activities
        curr_acts = db.scalars(
            select(WearableActivity).where(
                WearableActivity.athlete_id == athlete_id,
                WearableActivity.start_time >= curr_start,
            )
        ).all()

        # Prior period activities
        prior_acts = db.scalars(
            select(WearableActivity).where(
                WearableActivity.athlete_id == athlete_id,
                WearableActivity.start_time >= prior_start,
                WearableActivity.start_time < curr_start,
            )
        ).all()

        curr_duration = sum(a.duration_seconds // 60 for a in curr_acts)
        prior_duration = sum(a.duration_seconds // 60 for a in prior_acts)
        duration_delta_pct = round(((curr_duration - prior_duration) / max(prior_duration, 1)) * 100.0, 1) if prior_duration > 0 else None

        curr_distance = sum((a.distance_meters or 0.0) / 1000.0 for a in curr_acts)
        prior_distance = sum((a.distance_meters or 0.0) / 1000.0 for a in prior_acts)

        return {
            "period_days": period_days,
            "current_period": {
                "activity_count": len(curr_acts),
                "total_duration_minutes": curr_duration,
                "total_distance_km": round(curr_distance, 2),
            },
            "prior_period": {
                "activity_count": len(prior_acts),
                "total_duration_minutes": prior_duration,
                "total_distance_km": round(prior_distance, 2),
            },
            "deltas": {
                "duration_change_pct": duration_delta_pct,
                "activity_count_change": len(curr_acts) - len(prior_acts),
            },
        }
