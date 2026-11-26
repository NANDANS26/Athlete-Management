"""
Athlete Management Platform - Wearable Integrations & Telemetry API
Exposes secure OAuth 2.0 connection lifecycles, background synchronization,
mobile bridge ingestion contracts, and ACWR workload monitoring.
"""

from datetime import datetime, timezone, timedelta
import secrets
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, Path, Body, Request, Response, BackgroundTasks, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.database.session import get_db, SessionLocal
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.health import WearableConnection
from backend.app.database.models.integrations import OAuthState, WearableActivity, WearableSyncLog
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException, BadRequestException
from backend.app.integrations.registry import provider_registry
from backend.app.integrations.adapters.strava import StravaAdapter
from backend.app.integrations.crypto import encrypt_token, decrypt_token
from backend.app.integrations.sync import SyncEngine
from backend.app.integrations.workload import WorkloadEngine
from backend.app.integrations.contracts.mobile_bridges import (
    HealthConnectIngestPayload,
    HealthKitIngestPayload,
)

router = APIRouter(prefix="/integrations", tags=["Wearable Integrations & Telemetry"])


# --- Schemas ---

class OAuthConnectResponse(BaseModel):
    provider: str
    authorization_url: str
    state: str
    expires_at: str


class SyncTriggerResponse(BaseModel):
    sync_id: str
    status: str
    records_discovered: int
    records_inserted: int
    records_updated: int
    records_rejected: int
    error_message: Optional[str] = None


# --- Helper ---

def get_athlete_profile_for_user(db: Session, user: User) -> AthleteProfile:
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found for current user.")
    return profile


# --- Endpoints ---

@router.get("/providers")
def list_providers():
    """List all supported wearable integration providers and configuration state."""
    return provider_registry.list_providers()


@router.get("/connections")
def list_user_connections(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve all active and configured wearable connections for the authenticated athlete."""
    profile = get_athlete_profile_for_user(db, current_user)
    conns = db.scalars(
        select(WearableConnection).where(WearableConnection.athlete_id == profile.id)
    ).all()

    return [
        {
            "id": str(c.id),
            "provider": c.device_type,
            "isConnected": c.is_connected,
            "lastSyncedAt": c.last_synced_at.isoformat() if c.last_synced_at else None,
            "tokenExpiresAt": c.token_expires_at.isoformat() if c.token_expires_at else None,
            "scopes": c.scopes,
            "batteryLevel": c.battery_level,
        }
        for c in conns
    ]


@router.post("/{provider}/connect")
def initiate_oauth_connection(
    provider: str = Path(..., description="Provider code (e.g. strava, google_health)"),
    redirect_uri: Optional[str] = Query(None, description="Client redirect URI override"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate secure OAuth authorization URL with anti-CSRF state challenge."""
    profile = get_athlete_profile_for_user(db, current_user)
    adapter = provider_registry.get_provider(provider)
    if not adapter:
        raise NotFoundException(f"Integration provider '{provider}' is not supported.")

    if not adapter.is_configured:
        raise BadRequestException(
            f"Provider '{adapter.display_name}' credentials are not configured on host. "
            "Real external synchronization is currently blocked pending API keys."
        )

    # Generate cryptographically secure random state (32 bytes URL-safe)
    state = secrets.token_urlsafe(32)
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    oauth_state = OAuthState(
        state=state,
        athlete_id=profile.id,
        provider=provider,
        redirect_url=redirect_uri,
        expires_at=expires_at,
        used=False,
    )
    db.add(oauth_state)
    db.commit()

    auth_url = adapter.get_authorization_url(profile.id, state, redirect_uri)

    return OAuthConnectResponse(
        provider=provider,
        authorization_url=auth_url,
        state=state,
        expires_at=expires_at.isoformat(),
    )


@router.get("/{provider}/callback")
def handle_oauth_callback(
    provider: str = Path(...),
    code: str = Query(...),
    state: str = Query(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Handle provider authorization-code callback.
    Validates CSRF state, exchanges code for tokens, and persists encrypted credentials.
    """
    profile = get_athlete_profile_for_user(db, current_user)
    adapter = provider_registry.get_provider(provider)
    if not adapter:
        raise NotFoundException(f"Provider '{provider}' not found.")

    # 1. Validate State
    stored_state = db.get(OAuthState, state)
    if not stored_state:
        raise ForbiddenException("Invalid or unrecognized OAuth state parameter.")
    if stored_state.used:
        raise ForbiddenException("OAuth state parameter has already been used.")
    if stored_state.expires_at < datetime.now(timezone.utc):
        raise ForbiddenException("OAuth authorization state has expired.")
    if stored_state.athlete_id != profile.id:
        raise ForbiddenException("OAuth state does not belong to the authenticated athlete.")

    stored_state.used = True

    # 2. Exchange Code
    tokens = adapter.exchange_code(code, stored_state.redirect_url)

    # 3. Encrypt and persist connection
    conn = db.scalars(
        select(WearableConnection).where(
            WearableConnection.athlete_id == profile.id,
            WearableConnection.device_type == provider,
        )
    ).first()

    if not conn:
        conn = WearableConnection(
            athlete_id=profile.id,
            device_type=provider,
            is_connected=True,
            last_synced_at=datetime.now(timezone.utc),
        )
        db.add(conn)

    conn.is_connected = True
    conn.encrypted_access_token = encrypt_token(tokens.access_token)
    if tokens.refresh_token:
        conn.encrypted_refresh_token = encrypt_token(tokens.refresh_token)
    conn.token_expires_at = tokens.expires_at
    conn.scopes = tokens.scopes
    conn.provider_athlete_id = tokens.provider_athlete_id

    db.commit()
    db.refresh(conn)

    return {
        "message": f"Successfully connected to {adapter.display_name}.",
        "connection_id": str(conn.id),
        "provider": provider,
        "is_connected": True,
        "token_expires_at": conn.token_expires_at.isoformat() if conn.token_expires_at else None,
    }


@router.post("/{provider}/disconnect")
def disconnect_wearable(
    provider: str = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Disconnect wearable integration and wipe stored access and refresh tokens."""
    profile = get_athlete_profile_for_user(db, current_user)
    conn = db.scalars(
        select(WearableConnection).where(
            WearableConnection.athlete_id == profile.id,
            WearableConnection.device_type == provider,
        )
    ).first()

    if not conn:
        raise NotFoundException(f"No active connection found for provider '{provider}'.")

    # Optional remote revocation
    adapter = provider_registry.get_provider(provider)
    if adapter and conn.encrypted_access_token:
        raw_token = decrypt_token(conn.encrypted_access_token)
        if raw_token:
            adapter.revoke_access(raw_token)

    conn.is_connected = False
    conn.encrypted_access_token = None
    conn.encrypted_refresh_token = None
    conn.token_expires_at = None
    db.commit()

    return {"message": f"Successfully disconnected and purged tokens for {provider}."}


@router.post("/{provider}/sync")
def trigger_wearable_sync(
    provider: str = Path(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Trigger on-demand synchronization for connected wearable provider."""
    profile = get_athlete_profile_for_user(db, current_user)
    conn = db.scalars(
        select(WearableConnection).where(
            WearableConnection.athlete_id == profile.id,
            WearableConnection.device_type == provider,
            WearableConnection.is_connected == True,
        )
    ).first()

    if not conn:
        raise BadRequestException(f"Provider '{provider}' is not currently connected for this athlete.")

    sync_log = SyncEngine.sync_connection(db, conn.id, sync_type="manual")

    return SyncTriggerResponse(
        sync_id=str(sync_log.id),
        status=sync_log.status,
        records_discovered=sync_log.records_discovered,
        records_inserted=sync_log.records_inserted,
        records_updated=sync_log.records_updated,
        records_rejected=sync_log.records_rejected,
        error_message=sync_log.error_message,
    )


@router.get("/{provider}/sync-history")
def get_sync_history(
    provider: str = Path(...),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve historical synchronization audit records for athlete."""
    profile = get_athlete_profile_for_user(db, current_user)
    logs = db.scalars(
        select(WearableSyncLog)
        .where(
            WearableSyncLog.athlete_id == profile.id,
            WearableSyncLog.provider == provider,
        )
        .order_by(desc(WearableSyncLog.started_at))
        .limit(limit)
    ).all()

    return [
        {
            "id": str(log.id),
            "syncType": log.sync_type,
            "status": log.status,
            "recordsDiscovered": log.records_discovered,
            "recordsInserted": log.records_inserted,
            "recordsUpdated": log.records_updated,
            "recordsRejected": log.records_rejected,
            "startedAt": log.started_at.isoformat(),
            "completedAt": log.completed_at.isoformat() if log.completed_at else None,
            "errorMessage": log.error_message,
            "correlationId": log.correlation_id,
        }
        for log in logs
    ]


# --- Webhooks ---

@router.get("/strava/webhook")
def verify_strava_webhook_challenge(
    request: Request,
    hub_mode: Optional[str] = Query(None, alias="hub.mode"),
    hub_token: Optional[str] = Query(None, alias="hub.verify_token"),
    hub_challenge: Optional[str] = Query(None, alias="hub.challenge"),
):
    """Verification subscription endpoint for Strava webhooks."""
    adapter = provider_registry.get_provider("strava")
    if not adapter or not isinstance(adapter, StravaAdapter):
        return Response(status_code=status.HTTP_404_NOT_FOUND)

    challenge_response = adapter.verify_webhook_challenge(
        mode=hub_mode or "",
        token=hub_token or "",
        challenge=hub_challenge or "",
    )
    if challenge_response:
        return challenge_response
    return Response(status_code=status.HTTP_403_FORBIDDEN)


@router.post("/strava/webhook")
def receive_strava_webhook_event(
    background_tasks: BackgroundTasks,
    payload: Dict[str, Any] = Body(...),
    db: Session = Depends(get_db),
):
    """Process incoming Strava activity creation and update webhook events."""
    object_type = payload.get("object_type")
    aspect_type = payload.get("aspect_type")
    owner_id = str(payload.get("owner_id"))

    if object_type == "activity" and aspect_type in ("create", "update"):
        conn = db.scalars(
            select(WearableConnection).where(
                WearableConnection.device_type == "strava",
                WearableConnection.provider_athlete_id == owner_id,
                WearableConnection.is_connected == True,
            )
        ).first()

        if conn:
            # Dispatch background worker sync
            def _async_sync(connection_id: uuid.UUID):
                with SessionLocal() as async_db:
                    SyncEngine.sync_connection(async_db, connection_id, sync_type="webhook")

            background_tasks.add_task(_async_sync, conn.id)

    return {"status": "event_received"}


# --- Mobile On-Device Ingestion Contracts ---

@router.post("/health-connect/ingest", status_code=status.HTTP_201_CREATED)
def ingest_health_connect_telemetry(
    payload: HealthConnectIngestPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Ingest validated health and exercise telemetry from native Android Health Connect bridge.
    Handles deduplication and physical plausibility validation.
    """
    profile = get_athlete_profile_for_user(db, current_user)
    inserted = 0
    updated = 0

    for act in payload.activities:
        existing = db.scalars(
            select(WearableActivity).where(
                WearableActivity.athlete_id == profile.id,
                WearableActivity.provider == "health_connect",
                WearableActivity.provider_activity_id == act.record_id,
            )
        ).first()

        if existing:
            existing.activity_name = act.title or "Health Connect Activity"
            existing.sport_type = act.exercise_type
            existing.duration_seconds = act.duration_seconds
            existing.distance_meters = act.distance_meters
            existing.calories = act.energy_calories
            existing.raw_payload = act.metadata
            updated += 1
        else:
            new_act = WearableActivity(
                athlete_id=profile.id,
                provider="health_connect",
                provider_activity_id=act.record_id,
                activity_name=act.title or "Health Connect Activity",
                sport_type=act.exercise_type,
                start_time=act.start_time,
                duration_seconds=act.duration_seconds,
                distance_meters=act.distance_meters,
                calories=act.energy_calories,
                data_quality="valid",
                raw_payload=act.metadata,
            )
            db.add(new_act)
            inserted += 1

    # Record sync log
    sync_log = WearableSyncLog(
        athlete_id=profile.id,
        provider="health_connect",
        sync_type="mobile_bridge",
        status="success",
        records_discovered=len(payload.activities),
        records_inserted=inserted,
        records_updated=updated,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        correlation_id=f"hc-{uuid.uuid4().hex[:12]}",
    )
    db.add(sync_log)
    db.commit()

    return {
        "status": "success",
        "provider": "health_connect",
        "activities_inserted": inserted,
        "activities_updated": updated,
    }


@router.post("/healthkit/ingest", status_code=status.HTTP_201_CREATED)
def ingest_healthkit_telemetry(
    payload: HealthKitIngestPayload,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Ingest validated workouts and quantity samples from native Apple HealthKit bridge.
    Handles deduplication and physical plausibility validation.
    """
    profile = get_athlete_profile_for_user(db, current_user)
    inserted = 0
    updated = 0

    for workout in payload.workouts:
        existing = db.scalars(
            select(WearableActivity).where(
                WearableActivity.athlete_id == profile.id,
                WearableActivity.provider == "healthkit",
                WearableActivity.provider_activity_id == workout.uuid,
            )
        ).first()

        if existing:
            existing.sport_type = workout.workout_activity_type
            existing.duration_seconds = workout.duration_seconds
            existing.distance_meters = workout.total_distance_meters
            existing.calories = workout.total_energy_burned_kcal
            existing.raw_payload = workout.metadata
            updated += 1
        else:
            new_act = WearableActivity(
                athlete_id=profile.id,
                provider="healthkit",
                provider_activity_id=workout.uuid,
                activity_name=f"Apple Watch {workout.workout_activity_type}",
                sport_type=workout.workout_activity_type,
                start_time=workout.start_date,
                duration_seconds=workout.duration_seconds,
                distance_meters=workout.total_distance_meters,
                calories=workout.total_energy_burned_kcal,
                data_quality="valid",
                raw_payload=workout.metadata,
            )
            db.add(new_act)
            inserted += 1

    # Record sync log
    sync_log = WearableSyncLog(
        athlete_id=profile.id,
        provider="healthkit",
        sync_type="mobile_bridge",
        status="success",
        records_discovered=len(payload.workouts),
        records_inserted=inserted,
        records_updated=updated,
        started_at=datetime.now(timezone.utc),
        completed_at=datetime.now(timezone.utc),
        correlation_id=f"hk-{uuid.uuid4().hex[:12]}",
    )
    db.add(sync_log)
    db.commit()

    return {
        "status": "success",
        "provider": "healthkit",
        "workouts_inserted": inserted,
        "workouts_updated": updated,
    }


# --- Workload & ACWR ---

@router.get("/workload/acwr")
def get_workload_acwr(
    as_of_date: Optional[str] = Query(None, description="ISO Date (YYYY-MM-DD) for historical recomputation"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Calculate Acute-to-Chronic Workload Ratio (ACWR) and training impulse progression.
    Features operational guidance heuristics and strict non-diagnostic disclaimers.
    """
    profile = get_athlete_profile_for_user(db, current_user)
    calc_date = None
    if as_of_date:
        try:
            calc_date = datetime.strptime(as_of_date, "%Y-%m-%d").date()
        except ValueError:
            raise BadRequestException("Invalid date format. Expected YYYY-MM-DD.")

    return WorkloadEngine.calculate_acwr_for_athlete(db, profile.id, as_of_date=calc_date)
