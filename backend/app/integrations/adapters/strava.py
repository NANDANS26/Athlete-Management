"""
Athlete Management Platform - Strava API v3 Integration Adapter
Implements OAuth 2.0 authorization, token rotation, activity ingestion, and webhook handlers.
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

logger = logging.getLogger("athlete_management.integrations.strava")


class StravaAdapter(BaseWearableProvider):
    AUTH_URL = "https://www.strava.com/oauth/authorize"
    TOKEN_URL = "https://www.strava.com/oauth/token"
    DEAUTH_URL = "https://www.strava.com/oauth/deauthorize"
    BASE_API_URL = "https://www.strava.com/api/v3"

    @property
    def provider_name(self) -> str:
        return "strava"

    @property
    def display_name(self) -> str:
        return "Strava"

    @property
    def is_configured(self) -> bool:
        return bool(settings.STRAVA_CLIENT_ID and settings.STRAVA_CLIENT_SECRET)

    def get_authorization_url(
        self,
        athlete_id,
        state: str,
        redirect_uri: Optional[str] = None,
    ) -> str:
        if not self.is_configured:
            raise ValueError("Strava integration is not configured. Missing STRAVA_CLIENT_ID or STRAVA_CLIENT_SECRET.")

        params = {
            "client_id": settings.STRAVA_CLIENT_ID,
            "redirect_uri": redirect_uri or "http://localhost:5173/athlete/wearables/callback",
            "response_type": "code",
            "approval_prompt": "auto",
            "scope": "read,activity:read_all,profile:read_all",
            "state": state,
        }
        return f"{self.AUTH_URL}?{urllib.parse.urlencode(params)}"

    def exchange_code(self, code: str, redirect_uri: Optional[str] = None) -> TokenBundle:
        if not self.is_configured:
            raise ValueError("Strava integration is unconfigured.")

        payload = {
            "client_id": settings.STRAVA_CLIENT_ID,
            "client_secret": settings.STRAVA_CLIENT_SECRET,
            "code": code,
            "grant_type": "authorization_code",
        }

        with httpx.Client(timeout=10.0) as client:
            resp = client.post(self.TOKEN_URL, data=payload)
            if resp.status_code != 200:
                logger.error(f"Strava token exchange failed: HTTP {resp.status_code} - {resp.text}")
                raise ValueError(f"Strava token exchange failed: HTTP {resp.status_code}")

            data = resp.json()
            expires_at = (
                datetime.fromtimestamp(data["expires_at"], tz=timezone.utc)
                if "expires_at" in data
                else None
            )
            provider_ath_id = str(data.get("athlete", {}).get("id") or "")

            return TokenBundle(
                access_token=data["access_token"],
                refresh_token=data.get("refresh_token"),
                expires_at=expires_at,
                scopes=data.get("token_type"),
                provider_athlete_id=provider_ath_id or None,
            )

    def refresh_tokens(self, refresh_token: str) -> TokenBundle:
        if not self.is_configured:
            raise ValueError("Strava integration is unconfigured.")

        payload = {
            "client_id": settings.STRAVA_CLIENT_ID,
            "client_secret": settings.STRAVA_CLIENT_SECRET,
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        }

        with httpx.Client(timeout=10.0) as client:
            resp = client.post(self.TOKEN_URL, data=payload)
            if resp.status_code != 200:
                logger.error(f"Strava token refresh failed: HTTP {resp.status_code}")
                raise ValueError(f"Strava token refresh failed: HTTP {resp.status_code}")

            data = resp.json()
            expires_at = (
                datetime.fromtimestamp(data["expires_at"], tz=timezone.utc)
                if "expires_at" in data
                else None
            )

            return TokenBundle(
                access_token=data["access_token"],
                refresh_token=data.get("refresh_token") or refresh_token,
                expires_at=expires_at,
                scopes=data.get("token_type"),
            )

    def revoke_access(self, access_token: str) -> bool:
        if not self.is_configured:
            return True
        try:
            with httpx.Client(timeout=5.0) as client:
                resp = client.post(
                    self.DEAUTH_URL,
                    params={"access_token": access_token},
                )
                return resp.status_code == 200
        except Exception as e:
            logger.warning(f"Failed to deauthorize Strava token remotely: {e}")
            return False

    def fetch_activities(
        self,
        access_token: str,
        after_timestamp: Optional[datetime] = None,
        limit: int = 50,
    ) -> List[RawActivityData]:
        params = {"per_page": min(limit, 100)}
        if after_timestamp:
            params["after"] = int(after_timestamp.timestamp())

        headers = {"Authorization": f"Bearer {access_token}"}
        url = f"{self.BASE_API_URL}/athlete/activities"

        with httpx.Client(timeout=15.0) as client:
            resp = client.get(url, params=params, headers=headers)
            if resp.status_code != 200:
                logger.error(f"Failed to fetch Strava activities: HTTP {resp.status_code}")
                raise ValueError(f"Strava activities API error: HTTP {resp.status_code}")

            activities_json = resp.json()
            results: List[RawActivityData] = []

            for item in activities_json:
                start_dt_str = item.get("start_date") or item.get("start_date_local")
                if not start_dt_str:
                    continue

                try:
                    start_dt = datetime.fromisoformat(start_dt_str.replace("Z", "+00:00"))
                except Exception:
                    start_dt = datetime.now(timezone.utc)

                # Duration: moving_time or elapsed_time
                duration = int(item.get("moving_time") or item.get("elapsed_time") or 0)
                distance = float(item.get("distance") or 0.0)
                elev = float(item.get("total_elevation_gain") or 0.0)
                avg_hr = int(round(item["average_heartrate"])) if item.get("average_heartrate") else None
                max_hr = int(round(item["max_heartrate"])) if item.get("max_heartrate") else None

                # Calculate estimated workload score
                calories = float(item.get("calories") or (item.get("kilojoules") * 0.239 if item.get("kilojoules") else 0.0))
                workload = float(item.get("suffer_score") or (duration / 60.0 * (1.2 if (avg_hr and avg_hr > 150) else 1.0)))

                results.append(
                    RawActivityData(
                        provider_activity_id=str(item["id"]),
                        activity_name=item.get("name", "Strava Activity"),
                        sport_type=item.get("sport_type") or item.get("type", "Workout"),
                        start_time=start_dt,
                        duration_seconds=duration,
                        distance_meters=distance if distance > 0 else None,
                        elevation_gain_meters=elev if elev > 0 else None,
                        avg_heart_rate=avg_hr,
                        max_heart_rate=max_hr,
                        calories=calories if calories > 0 else None,
                        training_load=round(workload, 2) if workload > 0 else None,
                        raw_payload={
                            "id": item.get("id"),
                            "name": item.get("name"),
                            "type": item.get("type"),
                            "sport_type": item.get("sport_type"),
                            "timezone": item.get("timezone"),
                        },
                    )
                )

            return results

    def fetch_health_metrics(
        self,
        access_token: str,
        start_date: datetime,
        end_date: datetime,
    ) -> List[RawHealthMetricData]:
        # Strava primarily provides activities, not standalone continuous biometric telemetry
        return []

    def verify_webhook_challenge(self, mode: str, token: str, challenge: str) -> Optional[Dict[str, str]]:
        """Verify Strava webhook subscription handshake."""
        expected_token = settings.STRAVA_WEBHOOK_VERIFY_TOKEN
        if mode == "subscribe" and expected_token and token == expected_token:
            return {"hub.challenge": challenge}
        return None
