"""
Athlete Management Platform - Base Wearable Integration Interface
Provides common provider-agnostic abstractions and strict SI data transfer objects.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List, Dict, Any
import uuid


@dataclass
class TokenBundle:
    """OAuth token credentials returned after code exchange or token refresh."""
    access_token: str
    refresh_token: Optional[str] = None
    expires_at: Optional[datetime] = None
    scopes: Optional[str] = None
    provider_athlete_id: Optional[str] = None


@dataclass
class RawActivityData:
    """
    Normalized physical activity from an external provider using standard SI units.
    - distance: meters
    - duration: seconds
    - elevation: meters
    - heart rate: bpm
    """
    provider_activity_id: str
    activity_name: str
    sport_type: str
    start_time: datetime
    duration_seconds: int
    distance_meters: Optional[float] = None
    elevation_gain_meters: Optional[float] = None
    avg_heart_rate: Optional[int] = None
    max_heart_rate: Optional[int] = None
    calories: Optional[float] = None
    training_load: Optional[float] = None
    raw_payload: Optional[Dict[str, Any]] = field(default_factory=dict)


@dataclass
class RawHealthMetricData:
    """Normalized physiological sample (resting HR, HRV, sleep hours, steps)."""
    metric_code: str
    value: float
    unit: str
    recorded_at: datetime
    device_name: Optional[str] = None
    data_quality: str = "valid"


class BaseWearableProvider(ABC):
    """
    Abstract interface for wearable integration adapters.
    Ensures provider-independent authentication, token management, and telemetry retrieval.
    """

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider code identifier (e.g. 'strava', 'google_health')."""
        pass

    @property
    @abstractmethod
    def display_name(self) -> str:
        """Human-readable provider name for UI presentation."""
        pass

    @property
    @abstractmethod
    def is_configured(self) -> bool:
        """Whether valid client credentials exist in configuration."""
        pass

    @abstractmethod
    def get_authorization_url(self, athlete_id: uuid.UUID, state: str, redirect_uri: Optional[str] = None) -> str:
        """Generate provider-specific OAuth authorization consent URL with CSRF state."""
        pass

    @abstractmethod
    def exchange_code(self, code: str, redirect_uri: Optional[str] = None) -> TokenBundle:
        """Exchange temporary authorization code for access and refresh tokens."""
        pass

    @abstractmethod
    def refresh_tokens(self, refresh_token: str) -> TokenBundle:
        """Refresh expired access token using refresh token rotation."""
        pass

    @abstractmethod
    def revoke_access(self, access_token: str) -> bool:
        """Revoke authorization with remote provider."""
        pass

    @abstractmethod
    def fetch_activities(
        self,
        access_token: str,
        after_timestamp: Optional[datetime] = None,
        limit: int = 50,
    ) -> List[RawActivityData]:
        """Fetch chronological activities from provider."""
        pass

    @abstractmethod
    def fetch_health_metrics(
        self,
        access_token: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[RawHealthMetricData]:
        """Fetch physiological metrics and recovery samples from provider."""
        pass
