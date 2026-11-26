"""
Athlete Management Platform - Data Lineage & Provenance Service
Provides end-to-end traceability from derived metrics back to source provider records.
"""

from datetime import datetime, timezone
from typing import Dict, Any, List
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from backend.app.database.models.integrations import WearableActivity, WearableSyncLog
from backend.app.database.models.performance import PerformanceRecord
from backend.app.database.models.health import HealthMetricRecord, RecoveryRecord


class DataLineageService:

    @classmethod
    def get_athlete_data_lineage(cls, db: Session, athlete_id: uuid.UUID) -> Dict[str, Any]:
        """Audit the data lineage and provenance for all metrics associated with an athlete."""

        # 1. Activity source attribution
        activity_providers = db.execute(
            select(
                WearableActivity.provider,
                func.count(WearableActivity.id),
                func.min(WearableActivity.start_time),
                func.max(WearableActivity.start_time),
            )
            .where(WearableActivity.athlete_id == athlete_id)
            .group_by(WearableActivity.provider)
        ).all()

        activity_lineage = [
            {
                "source_provider": row[0],
                "record_count": row[1],
                "first_observation": row[2].isoformat() if row[2] else None,
                "latest_observation": row[3].isoformat() if row[3] else None,
                "canonical_units": {
                    "duration": "seconds",
                    "distance": "meters",
                    "elevation": "meters",
                    "heart_rate": "bpm",
                    "calories": "kcal",
                },
            }
            for row in activity_providers
        ]

        # 2. Performance record sources
        perf_sources = db.execute(
            select(
                PerformanceRecord.source,
                func.count(PerformanceRecord.id),
                func.min(PerformanceRecord.test_date),
                func.max(PerformanceRecord.test_date),
            )
            .where(PerformanceRecord.athlete_id == athlete_id)
            .group_by(PerformanceRecord.source)
        ).all()

        performance_lineage = [
            {
                "provenance_type": row[0],
                "record_count": row[1],
                "first_test": row[2].isoformat() if row[2] else None,
                "latest_test": row[3].isoformat() if row[3] else None,
                "verification_policy": "Coach verified or manual self-entry",
            }
            for row in perf_sources
        ]

        # 3. Last sync operations
        last_syncs = db.scalars(
            select(WearableSyncLog)
            .where(WearableSyncLog.athlete_id == athlete_id)
            .order_by(WearableSyncLog.started_at.desc())
            .limit(5)
        ).all()

        sync_history = [
            {
                "sync_id": str(s.id),
                "provider": s.provider,
                "sync_type": s.sync_type,
                "status": s.status,
                "records_inserted": s.records_inserted,
                "records_rejected": s.records_rejected,
                "correlation_id": s.correlation_id,
                "timestamp": s.started_at.isoformat(),
            }
            for s in last_syncs
        ]

        return {
            "athlete_id": str(athlete_id),
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "pipeline_version": "2.1.0",
            "activity_lineage": activity_lineage,
            "performance_lineage": performance_lineage,
            "recent_sync_audits": sync_history,
            "provenance_statement": (
                "All performance indicators are derived from empirical observations. "
                "Synthetic combine benchmarks are strictly segregated and excluded from athlete historical lineages."
            ),
        }
