"""
Athlete Management Platform - Athlete Health, Biometrics & Wearables API
Endpoints for physiological metrics, recovery scores, sleep analysis, injury tracking, and wearable integrations.
"""

from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, func

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.health import (
    HealthMetricType,
    HealthMetricRecord,
    WearableDevice,
    WearableConnection,
    RecoveryRecord,
    InjuryRecord,
)
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException

router = APIRouter(tags=["Athlete Health & Wearables"])


# --- Schemas ---

class HealthMetricCreate(BaseModel):
    metric_code: str
    value: float
    unit: str
    recorded_at: Optional[datetime] = None
    source: Optional[str] = "manual"
    device_name: Optional[str] = None


class RecoveryRecordCreate(BaseModel):
    recovery_score: float = Field(..., ge=0, le=100)
    resting_hr_bpm: Optional[int] = None
    resting_hr: Optional[int] = None
    sleep_quality_pct: Optional[float] = None
    sleep_score: Optional[float] = None
    sleep_duration_hours: Optional[float] = None
    fatigue_level: Optional[float] = None
    fatigue_score: Optional[int] = None
    muscle_soreness_score: Optional[int] = None
    stress_level: Optional[int] = None
    notes: Optional[str] = None
    recorded_at: Optional[datetime] = None


class WearableConnectionCreate(BaseModel):
    device_type: str = "google_fit"
    provider: Optional[str] = None  # Frontend alias


# --- Endpoints ---

@router.get("/health-metrics")
def list_health_metrics(
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return []

    records = db.scalars(
        select(HealthMetricRecord)
        .where(HealthMetricRecord.athlete_id == profile.id)
        .order_by(desc(HealthMetricRecord.recorded_at))
        .limit(limit)
    ).all()

    return [
        {
            "id": str(r.id),
            "metricTypeId": r.metric_type_id,
            "metricCode": r.metric_code,
            "value": r.value,
            "unit": r.unit,
            "recordedAt": r.recorded_at.isoformat(),
            "source": r.source,
            "deviceName": r.device_name,
        }
        for r in records
    ]


@router.post("/health-metrics", status_code=status.HTTP_201_CREATED)
def record_health_metric(
    payload: HealthMetricCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    metric_type = db.scalars(
        select(HealthMetricType).where(HealthMetricType.code == payload.metric_code)
    ).first()

    rec = HealthMetricRecord(
        athlete_id=profile.id,
        metric_type_id=metric_type.id if metric_type else None,
        metric_code=payload.metric_code,
        value=payload.value,
        unit=payload.unit,
        recorded_at=payload.recorded_at or datetime.now(timezone.utc),
        source=payload.source or "manual",
        device_name=payload.device_name,
        data_quality="verified",
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    return {
        "id": str(rec.id),
        "metricCode": rec.metric_code,
        "value": rec.value,
        "unit": rec.unit,
        "recordedAt": rec.recorded_at.isoformat(),
        "source": rec.source,
    }


@router.get("/health-metrics/latest")
def get_latest_health_metrics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return {}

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

    recovery_score = rec.recovery_score if rec else None
    resting_hr = rec.resting_hr if rec and rec.resting_hr else profile.resting_heart_rate
    sleep_score = rec.sleep_quality_pct if rec and rec.sleep_quality_pct else None

    return {
        "recoveryScore": recovery_score,
        "restingHeartRate": resting_hr,
        "restingHr": resting_hr,
        "sleepScore": sleep_score,
        "sleepDurationHours": profile.sleep_hours,
        "fatigueScore": int(rec.fatigue_level / 10) if rec and rec.fatigue_level is not None else None,
        "activeInjuriesCount": len(injuries),
        "lastUpdated": rec.recorded_at.isoformat() if rec else None,
        "hasTelemetry": rec is not None,
    }


@router.get("/health-metrics/history")
def get_health_metric_history(
    metric_code: Optional[str] = "recovery",
    days: int = Query(14, ge=1, le=90),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return {"history": []}

    recs = db.scalars(
        select(RecoveryRecord)
        .where(RecoveryRecord.athlete_id == profile.id)
        .order_by(RecoveryRecord.recorded_at.asc())
        .limit(days)
    ).all()

    history = []
    for r in recs:
        val = r.recovery_score
        if metric_code in ("resting_hr", "resting_heart_rate"):
            val = r.resting_hr or 60
        elif metric_code in ("sleep", "sleep_score"):
            val = r.sleep_quality_pct or 85

        history.append({
            "date": r.recorded_at.strftime("%Y-%m-%d"),
            "value": val,
        })

    return {"metricCode": metric_code, "history": history}


@router.get("/health/recovery")
def get_athlete_recovery(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return {"recoveryScore": None, "status": "No Profile", "readiness": "No profile found", "hasTelemetry": False}

    rec = db.scalars(
        select(RecoveryRecord)
        .where(RecoveryRecord.athlete_id == profile.id)
        .order_by(desc(RecoveryRecord.recorded_at))
    ).first()

    if not rec:
        return {
            "recoveryScore": None,
            "status": "No Telemetry",
            "readiness": "No recovery data recorded. Log or connect a sensor to view readiness.",
            "restingHeartRate": profile.resting_heart_rate,
            "sleepScore": None,
            "recordedDate": None,
            "hasTelemetry": False,
        }

    score = rec.recovery_score
    status_str = "Optimal" if score >= 80 else ("Moderate" if score >= 60 else "Sub-optimal")
    readiness = "Ready for competition & heavy load" if score >= 80 else "Light active recovery recommended"

    return {
        "recoveryScore": score,
        "status": status_str,
        "readiness": readiness,
        "restingHeartRate": rec.resting_hr if rec.resting_hr else profile.resting_heart_rate,
        "sleepScore": rec.sleep_quality_pct,
        "recordedDate": rec.recorded_at.isoformat(),
        "hasTelemetry": True,
    }


@router.post("/health/recovery", status_code=status.HTTP_201_CREATED)
def record_athlete_recovery(
    payload: RecoveryRecordCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    rec = RecoveryRecord(
        athlete_id=profile.id,
        recorded_at=payload.recorded_at or datetime.now(timezone.utc),
        recovery_score=payload.recovery_score,
        resting_hr=payload.resting_hr or payload.resting_hr_bpm or 60,
        sleep_quality_pct=payload.sleep_score or payload.sleep_quality_pct or 85.0,
        fatigue_level=float(payload.fatigue_score * 10) if payload.fatigue_score else (payload.fatigue_level or 20.0),
        notes=payload.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    return {
        "id": str(rec.id),
        "recoveryScore": rec.recovery_score,
        "recordedAt": rec.recorded_at.isoformat(),
    }


@router.get("/wearables/devices")
def list_supported_wearables(db: Session = Depends(get_db)):
    devices = db.scalars(select(WearableDevice).order_by(WearableDevice.name)).all()
    if not devices:
        defaults = [
            WearableDevice(name="Google Fit", device_type="google_fit", description="Google Fit Health and Activity Tracking"),
            WearableDevice(name="Strava", device_type="strava", description="Strava GPS Cycling & Running Tracking"),
            WearableDevice(name="Bluetooth HR Sensor", device_type="bluetooth", description="Standard BLE Polar / Garmin Heart Rate Strap"),
        ]
        db.add_all(defaults)
        db.commit()
        devices = defaults

    return [
        {
            "id": d.id,
            "name": d.name,
            "deviceType": d.device_type,
            "description": d.description,
        }
        for d in devices
    ]


@router.get("/wearables/connections")
def list_wearable_connections(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return []

    conns = db.scalars(
        select(WearableConnection).where(WearableConnection.athlete_id == profile.id)
    ).all()

    return [
        {
            "id": str(c.id),
            "deviceType": c.device_type,
            "provider": c.device_type,
            "isConnected": c.is_connected,
            "isActive": c.is_connected,
            "lastSyncedAt": c.last_synced_at.isoformat() if c.last_synced_at else None,
            "batteryLevel": c.battery_level,
        }
        for c in conns
    ]


@router.post("/wearables/connections", status_code=status.HTTP_201_CREATED)
def connect_wearable_device(
    payload: WearableConnectionCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    dtype = payload.device_type or payload.provider or "google_fit"
    existing = db.scalars(
        select(WearableConnection).where(
            WearableConnection.athlete_id == profile.id,
            WearableConnection.device_type == dtype,
        )
    ).first()

    if existing:
        existing.is_connected = True
        existing.last_synced_at = datetime.now(timezone.utc)
        db.commit()
        return {
            "id": str(existing.id),
            "deviceType": existing.device_type,
            "isConnected": True,
            "lastSyncedAt": existing.last_synced_at.isoformat(),
        }

    conn = WearableConnection(
        athlete_id=profile.id,
        device_type=dtype,
        is_connected=True,
        last_synced_at=datetime.now(timezone.utc),
        battery_level=95,
    )
    db.add(conn)
    db.commit()
    db.refresh(conn)

    return {
        "id": str(conn.id),
        "deviceType": conn.device_type,
        "isConnected": conn.is_connected,
        "lastSyncedAt": conn.last_synced_at.isoformat(),
    }


@router.post("/wearables/connections/{connection_id}/sync")
def sync_wearable_connection(
    connection_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conn = db.get(WearableConnection, connection_id)
    if not conn:
        raise NotFoundException("Wearable connection not found")

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile or conn.athlete_id != profile.id:
        raise ForbiddenException("Unauthorized to sync this wearable connection")

    conn.last_synced_at = datetime.now(timezone.utc)
    db.commit()

    return {
        "message": f"Connection verified for {conn.device_type}. External provider sync is currently unconfigured (no third-party OAuth credentials configured).",
        "lastSyncedAt": conn.last_synced_at.isoformat(),
        "syncedRecords": 0,
        "status": "unconfigured_provider",
    }
