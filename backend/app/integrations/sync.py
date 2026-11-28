"""
Athlete Management Platform - Background Synchronization Engine
Executes idempotent, checkpoint-based synchronization across external wearable providers.
Handles token expiration, physical plausibility filtering, and sync audit logging.
"""

from datetime import datetime, timezone
from typing import Optional, Dict, Any, List, Tuple
import uuid
import logging
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.database.models.health import WearableConnection, HealthMetricRecord, RecoveryRecord
from backend.app.database.models.integrations import WearableActivity, WearableSyncLog
from backend.app.database.models.analytics import DataQualityRejection
from backend.app.integrations.registry import provider_registry
from backend.app.integrations.crypto import decrypt_token, encrypt_token
from backend.app.core.logging import get_current_correlation_id

logger = logging.getLogger("athlete_management.integrations.sync")


class SyncEngine:
    """
    Native background synchronization manager.
    Idempotent and resilient against partial network failures.
    """

    SENSITIVE_PAYLOAD_KEYS = {
        "access_token", "refresh_token", "token", "authorization", "bearer",
        "secret", "client_secret", "password", "email", "phone", "ssn",
        "api_key", "credential", "credentials", "id_token"
    }

    @classmethod
    def scrub_sensitive_payload(cls, payload: Any) -> Any:
        """Recursively scrub credential tokens and personal identifiable information from vendor payloads."""
        if isinstance(payload, dict):
            scrubbed = {}
            for k, v in payload.items():
                key_lower = str(k).lower()
                if any(sub in key_lower for sub in cls.SENSITIVE_PAYLOAD_KEYS):
                    scrubbed[k] = "[REDACTED]"
                else:
                    scrubbed[k] = cls.scrub_sensitive_payload(v)
            return scrubbed
        elif isinstance(payload, list):
            return [cls.scrub_sensitive_payload(item) for item in payload]
        elif isinstance(payload, str):
            if "@" in payload and "." in payload and len(payload) < 100:
                return "[REDACTED_EMAIL]"
            return payload
        return payload

    @staticmethod
    def validate_activity_plausibility(activity_data) -> Tuple[bool, Optional[str]]:
        """Physical plausibility bounds check."""
        if activity_data.duration_seconds <= 0:
            return False, "Duration must be greater than 0 seconds"
        if activity_data.duration_seconds > 86400:
            return False, "Duration exceeds plausible single-session limit (24 hours)"
        if activity_data.distance_meters is not None and activity_data.distance_meters < 0:
            return False, "Distance cannot be negative"
        if activity_data.avg_heart_rate is not None and (activity_data.avg_heart_rate < 30 or activity_data.avg_heart_rate > 240):
            return False, f"Average heart rate {activity_data.avg_heart_rate} bpm outside human physiological bounds (30-240)"
        if activity_data.max_heart_rate is not None and (activity_data.max_heart_rate < 30 or activity_data.max_heart_rate > 250):
            return False, f"Max heart rate {activity_data.max_heart_rate} bpm exceeds plausible human maximum (250)"
        return True, None

    @classmethod
    def process_and_store_activities(
        cls,
        db: Session,
        athlete_id: uuid.UUID,
        provider: str,
        activities: list,
    ) -> Tuple[int, int, int]:
        """
        Process, plausibility-check, and idempotently store raw activities.
        Returns (inserted, updated, rejected).
        """
        inserted = 0
        updated = 0
        rejected = 0

        for act in activities:
            is_valid, reject_reason = cls.validate_activity_plausibility(act)
            if not is_valid:
                rejected += 1
                raw = act.raw_payload or {"provider_activity_id": act.provider_activity_id}
                scrubbed_payload = cls.scrub_sensitive_payload(raw)
                rej = DataQualityRejection(
                    athlete_id=athlete_id,
                    provider=provider,
                    record_type="activity",
                    reason=reject_reason or "Plausibility check failed",
                    raw_payload=scrubbed_payload,
                )
                db.add(rej)
                continue

            existing = db.scalars(
                select(WearableActivity).where(
                    WearableActivity.athlete_id == athlete_id,
                    WearableActivity.provider == provider,
                    WearableActivity.provider_activity_id == act.provider_activity_id,
                )
            ).first()

            if existing:
                existing.activity_name = act.activity_name
                existing.sport_type = act.sport_type
                existing.duration_seconds = int(act.duration_seconds)
                existing.distance_meters = act.distance_meters
                existing.elevation_gain_meters = act.elevation_gain_meters
                existing.avg_heart_rate = int(act.avg_heart_rate) if act.avg_heart_rate else None
                existing.max_heart_rate = int(act.max_heart_rate) if act.max_heart_rate else None
                existing.calories = act.calories
                existing.training_load = act.training_load
                existing.raw_payload = act.raw_payload
                updated += 1
            else:
                new_act = WearableActivity(
                    athlete_id=athlete_id,
                    provider=provider,
                    provider_activity_id=act.provider_activity_id,
                    activity_name=act.activity_name,
                    sport_type=act.sport_type,
                    start_time=act.start_time,
                    duration_seconds=int(act.duration_seconds),
                    distance_meters=act.distance_meters,
                    elevation_gain_meters=act.elevation_gain_meters,
                    avg_heart_rate=int(act.avg_heart_rate) if act.avg_heart_rate else None,
                    max_heart_rate=int(act.max_heart_rate) if act.max_heart_rate else None,
                    calories=act.calories,
                    training_load=act.training_load,
                    data_quality="valid",
                    raw_payload=act.raw_payload,
                )
                db.add(new_act)
                inserted += 1

        db.commit()
        return inserted, updated, rejected

    @classmethod
    def sync_connection(
        cls,
        db: Session,
        connection_id: uuid.UUID,
        sync_type: str = "manual",
        correlation_id: Optional[str] = None,
    ) -> WearableSyncLog:
        corr_id = correlation_id or get_current_correlation_id()
        conn = db.get(WearableConnection, connection_id)
        if not conn:
            raise ValueError(f"Wearable connection {connection_id} not found.")

        provider = provider_registry.get_provider(conn.device_type)
        if not provider:
            raise ValueError(f"Unsupported provider: {conn.device_type}")

        # Initialize audit sync log
        sync_log = WearableSyncLog(
            athlete_id=conn.athlete_id,
            provider=conn.device_type,
            sync_type=sync_type,
            status="in_progress",
            correlation_id=corr_id,
            started_at=datetime.now(timezone.utc),
        )
        db.add(sync_log)
        db.commit()
        db.refresh(sync_log)

        try:
            # 1. Decrypt access token
            raw_access_token = decrypt_token(conn.encrypted_access_token)
            raw_refresh_token = decrypt_token(conn.encrypted_refresh_token)

            if not raw_access_token:
                sync_log.status = "failed"
                sync_log.error_message = "No access token found for connection (re-authentication required)."
                sync_log.completed_at = datetime.now(timezone.utc)
                db.commit()
                return sync_log

            # 2. Check for token expiration and refresh if necessary
            now = datetime.now(timezone.utc)
            if conn.token_expires_at and conn.token_expires_at <= now:
                if raw_refresh_token:
                    logger.info(f"Access token for connection {conn.id} expired. Refreshing token with {conn.device_type}...")
                    try:
                        new_tokens = provider.refresh_tokens(raw_refresh_token)
                        conn.encrypted_access_token = encrypt_token(new_tokens.access_token)
                        if new_tokens.refresh_token:
                            conn.encrypted_refresh_token = encrypt_token(new_tokens.refresh_token)
                        conn.token_expires_at = new_tokens.expires_at
                        raw_access_token = new_tokens.access_token
                        db.commit()
                    except Exception as ref_err:
                        logger.error(f"Token refresh failed: {ref_err}")
                        sync_log.status = "failed"
                        sync_log.error_message = f"Token refresh failed: {str(ref_err)}"
                        sync_log.completed_at = datetime.now(timezone.utc)
                        db.commit()
                        return sync_log

            # 3. Fetch activities from provider
            last_checkpoint = conn.last_synced_at
            raw_activities = provider.fetch_activities(
                access_token=raw_access_token,
                after_timestamp=last_checkpoint,
                limit=100,
            )
            sync_log.records_discovered = len(raw_activities)

            inserted, updated, rejected = cls.process_and_store_activities(
                db=db,
                athlete_id=conn.athlete_id,
                provider=conn.device_type,
                activities=raw_activities,
            )

            # 4. Update connection and sync log status
            conn.last_synced_at = datetime.now(timezone.utc)
            sync_log.records_inserted = inserted
            sync_log.records_updated = updated
            sync_log.records_rejected = rejected
            sync_log.status = "success" if rejected == 0 else "partial"
            sync_log.completed_at = datetime.now(timezone.utc)

            db.commit()
            return sync_log

        except Exception as e:
            logger.exception(f"Sync execution failed for connection {conn.id}: {e}")
            db.rollback()
            sync_log.status = "failed"
            sync_log.error_message = str(e)
            sync_log.completed_at = datetime.now(timezone.utc)
            db.commit()
            return sync_log
