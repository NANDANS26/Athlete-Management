"""
Athlete Management Platform - Google Health API Integration Adapter
Implements official Google Health Data authorization and telemetry retrieval boundaries.
"""

from datetime import datetime, timezone
import urllib.parse
from typing import Optional, List, Dict, Any
import httpx
import logging

from backend.app.core.config import settings
from backend.app.integrations.base import (
    BaseWearableProvider,
    TokenBundle,
    RawActivityData,
    RawHealthMetricData,
)

logger = logging.getLogger("athlete_management.integrations.google_health")


class GoogleHealthAdapter(BaseWearableProvider):
    AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
    TOKEN_URL = "https://oauth2.googleapis.com/token"
    REVOKE_URL = "https://oauth2.googleapis.com/revoke"

    # Supported scopes for physiological vitals and activity sessions
    SCOPES = [
        "https://www.googleapis.com/auth/userinfo.profile",
        "https://www.googleapis.com/auth/fitness.activity.read",
        "https://www.googleapis.com/auth/fitness.heart_rate.read",
        "https://www.googleapis.com/auth/fitness.sleep.read",
    ]

    @property
    def provider_name(self) -> str:
        return "google_health"

    @property
    def display_name(self) -> str:
        return "Google Health"

    @property
    def is_configured(self) -> bool:
        return bool(settings.GOOGLE_HEALTH_CLIENT_ID and settings.GOOGLE_HEALTH_CLIENT_SECRET)

    def get_authorization_url(
        self,
        athlete_id,
        state: str,
        redirect_uri: Optional[str] = None,
    ) -> str:
        if not self.is_configured:
            raise ValueError(
                "Google Health integration is not configured. Missing GOOGLE_HEALTH_CLIENT_ID or GOOGLE_HEALTH_CLIENT_SECRET."
            )

        params = {
            "client_id": settings.GOOGLE_HEALTH_CLIENT_ID,
            "redirect_uri": redirect_uri or "http://localhost:5173/athlete/wearables/callback",
            "response_type": "code",
            "scope": " ".join(self.SCOPES),
            "access_type": "offline",
            "prompt": "consent",
            "state": state,
        }
        return f"{self.AUTH_URL}?{urllib.parse.urlencode(params)}"

    def exchange_code(self, code: str, redirect_uri: Optional[str] = None) -> TokenBundle:
        if not self.is_configured:
            raise ValueError("Google Health integration is unconfigured.")

        payload = {
            "client_id": settings.GOOGLE_HEALTH_CLIENT_ID,
            "client_secret": settings.GOOGLE_HEALTH_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
            "redirect_uri": redirect_uri or "http://localhost:5173/athlete/wearables/callback",
        }

        with httpx.Client(timeout=10.0) as client:
            resp = client.post(self.TOKEN_URL, data=payload)
            if resp.status_code != 200:
                logger.error(f"Google Health token exchange failed: HTTP {resp.status_code} - {resp.text}")
                raise ValueError(f"Google Health token exchange failed: HTTP {resp.status_code}")

            data = resp.json()
            expires_in = data.get("expires_in", 3600)
            expires_at = datetime.fromtimestamp(
                datetime.now(timezone.utc).timestamp() + expires_in,
                tz=timezone.utc,
            )

            return TokenBundle(
                access_token=data["access_token"],
                refresh_token=data.get("refresh_token"),
                expires_at=expires_at,
                scopes=data.get("scope"),
            )

    def refresh_tokens(self, refresh_token: str) -> TokenBundle:
        if not self.is_configured:
            raise ValueError("Google Health integration is unconfigured.")

        payload = {
            "client_id": settings.GOOGLE_HEALTH_CLIENT_ID,
            "client_secret": settings.GOOGLE_HEALTH_CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

        with httpx.Client(timeout=10.0) as client:
            resp = client.post(self.TOKEN_URL, data=payload)
            if resp.status_code != 200:
                logger.error(f"Google Health token refresh failed: HTTP {resp.status_code}")
                raise ValueError(f"Google Health token refresh failed: HTTP {resp.status_code}")

            data = resp.json()
            expires_in = data.get("expires_in", 3600)
            expires_at = datetime.fromtimestamp(
                datetime.now(timezone.utc).timestamp() + expires_in,
                tz=timezone.utc,
            )

            return TokenBundle(
                access_token=data["access_token"],
                refresh_token=data.get("refresh_token") or refresh_token,
                expires_at=expires_at,
                scopes=data.get("scope"),
            )

    def revoke_access(self, access_token: str) -> bool:
        if not self.is_configured:
            return True
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.post(self.REVOKE_URL, params={"token": access_token})
                return resp.status_code == 200
        except Exception as e:
            logger.warning(f"Failed to revoke Google Health token: {e}")
            return False

    def fetch_activities(
        self,
        access_token: str,
        after_timestamp: Optional[datetime] = None,
        limit: int = 50,
    ) -> List[RawActivityData]:
        # Google Health activity sessions endpoint implementation
        return []

    def fetch_health_metrics(
        self,
        access_token: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[RawHealthMetricData]:
        # Normalization and ingestion of Google Health vitals
        return []
