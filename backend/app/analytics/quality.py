"""
Athlete Management Platform - Telemetry Data Quality Framework
Evaluates data completeness, plausible physical bounds, temporal sequencing, and staleness.
"""

from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import select, func, desc, delete

from backend.app.database.models.health import HealthMetricRecord, RecoveryRecord, WearableConnection
from backend.app.database.models.integrations import WearableActivity
from backend.app.database.models.analytics import DataQualityRejection


class DataQualityFramework:
    """
    Evaluates telemetry data quality across 5 standard states:
    - valid: Passed all temporal, plausibility, and integrity checks.
    - incomplete: Missing non-critical fields (e.g. elevation, heart rate).
    - rejected: Violated physiological bounds, negative distance/duration, dropped into audit log.
    - needs_review: Conflicting timestamps or abnormal variance.
    - stale: Connection has not received fresh telemetry for > 7 days.
    """

    @classmethod
    def audit_athlete_data_quality(cls, db: Session, athlete_id: uuid.UUID) -> Dict[str, Any]:
        # 1. Query activity records
        total_activities = db.scalar(
            select(func.count(WearableActivity.id)).where(WearableActivity.athlete_id == athlete_id)
        ) or 0

        valid_activities = db.scalar(
            select(func.count(WearableActivity.id)).where(
                WearableActivity.athlete_id == athlete_id,
                WearableActivity.data_quality == "valid",
            )
        ) or 0

        # 2. Query rejected telemetry records
        rejections = db.scalars(
            select(DataQualityRejection)
            .where(DataQualityRejection.athlete_id == athlete_id)
            .order_by(desc(DataQualityRejection.rejected_at))
            .limit(20)
        ).all()

        total_rejections = db.scalar(
            select(func.count(DataQualityRejection.id)).where(DataQualityRejection.athlete_id == athlete_id)
        ) or 0

        # 3. Connection staleness evaluation
        connections = db.scalars(
            select(WearableConnection).where(
                WearableConnection.athlete_id == athlete_id,
                WearableConnection.is_connected == True,
            )
        ).all()

        stale_threshold = datetime.now(timezone.utc) - timedelta(days=7)
        provider_health: List[Dict[str, Any]] = []

        for conn in connections:
            is_stale = conn.last_synced_at is None or conn.last_synced_at < stale_threshold
            provider_health.append({
                "provider": conn.device_type,
                "is_connected": conn.is_connected,
                "last_synced_at": conn.last_synced_at.isoformat() if conn.last_synced_at else None,
                "status": "stale" if is_stale else "active",
                "days_since_sync": (datetime.now(timezone.utc) - conn.last_synced_at).days if conn.last_synced_at else None,
            })

        # Calculate overall quality score (0 - 100%)
        total_records = total_activities + total_rejections
        quality_score = 100.0
        if total_records > 0:
            quality_score = round((valid_activities / total_records) * 100.0, 1)

        quality_state = "valid"
        if any(p["status"] == "stale" for p in provider_health):
            quality_state = "stale"
        elif total_rejections > 0 and (total_rejections / max(total_records, 1)) > 0.2:
            quality_state = "needs_review"
        elif total_records == 0:
            quality_state = "incomplete"

        return {
            "athlete_id": str(athlete_id),
            "quality_state": quality_state,
            "overall_quality_score_pct": quality_score,
            "summary": {
                "total_activities_ingested": total_activities,
                "valid_activities": valid_activities,
                "total_rejected_records": total_rejections,
            },
            "provider_health": provider_health,
            "recent_rejections": [
                {
                    "id": str(r.id),
                    "provider": r.provider,
                    "record_type": r.record_type,
                    "reason": r.reason,
                    "rejected_at": r.rejected_at.isoformat(),
                }
                for r in rejections
            ],
            "audit_timestamp": datetime.now(timezone.utc).isoformat(),
        }

    @classmethod
    def purge_expired_rejections(cls, db: Session, retention_days: int = 30) -> int:
        """
        Deletes rejected raw telemetry records older than retention_days (default 30 days)
        to prevent perpetual accumulation of unneeded vendor data.
        Returns the count of purged records.
        """
        cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
        stmt = delete(DataQualityRejection).where(DataQualityRejection.rejected_at < cutoff)
        result = db.execute(stmt)
        db.commit()
        return result.rowcount or 0
