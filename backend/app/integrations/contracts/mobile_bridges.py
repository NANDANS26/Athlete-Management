"""
Athlete Management Platform - Mobile On-Device Health Bridge Contracts
Defines schemas, ingestion contracts, and architectural boundaries for
Android Health Connect and Apple HealthKit client bridges.
"""

from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Android Health Connect Bridge Contract
# ---------------------------------------------------------------------------

class HealthConnectHeartRateSample(BaseModel):
    timestamp: datetime
    beats_per_minute: int = Field(..., ge=30, le=250)


class HealthConnectActivityRecord(BaseModel):
    record_id: str
    exercise_type: str
    title: Optional[str] = "Health Connect Activity"
    start_time: datetime
    end_time: datetime
    duration_seconds: int = Field(..., gt=0)
    distance_meters: Optional[float] = Field(None, ge=0.0)
    energy_calories: Optional[float] = Field(None, ge=0.0)
    samples: Optional[List[HealthConnectHeartRateSample]] = None
    metadata: Optional[Dict[str, Any]] = None


class HealthConnectSleepSession(BaseModel):
    session_id: str
    start_time: datetime
    end_time: datetime
    duration_hours: float = Field(..., ge=0.0, le=24.0)
    sleep_score: Optional[float] = Field(None, ge=0.0, le=100.0)


class HealthConnectIngestPayload(BaseModel):
    """
    Contract delivered by native Android Health Connect synchronization bridge.
    Web browsers cannot query Health Connect directly.
    """
    device_manufacturer: str = "Android"
    device_model: Optional[str] = None
    os_version: Optional[str] = None
    sync_checkpoint: Optional[str] = None
    activities: List[HealthConnectActivityRecord] = []
    sleep_sessions: List[HealthConnectSleepSession] = []
    daily_steps: Optional[int] = Field(None, ge=0)
    resting_heart_rate: Optional[int] = Field(None, ge=30, le=220)


# ---------------------------------------------------------------------------
# Apple HealthKit Bridge Contract
# ---------------------------------------------------------------------------

class HealthKitQuantitySample(BaseModel):
    uuid: str
    sample_type: str  # HKQuantityTypeIdentifierHeartRate, HKQuantityTypeIdentifierDistanceWalkingRunning...
    value: float
    unit: str
    start_date: datetime
    end_date: datetime
    device_name: Optional[str] = None


class HealthKitWorkoutRecord(BaseModel):
    uuid: str
    workout_activity_type: str
    duration_seconds: int = Field(..., gt=0)
    total_distance_meters: Optional[float] = Field(None, ge=0.0)
    total_energy_burned_kcal: Optional[float] = Field(None, ge=0.0)
    start_date: datetime
    end_date: datetime
    metadata: Optional[Dict[str, Any]] = None


class HealthKitIngestPayload(BaseModel):
    """
    Contract delivered by native iOS HealthKit synchronization bridge.
    Standard web applications cannot query HealthKit directly without native client execution.
    """
    app_version: str
    device_model: str = "Apple iPhone"
    system_version: Optional[str] = None
    workouts: List[HealthKitWorkoutRecord] = []
    samples: List[HealthKitQuantitySample] = []
