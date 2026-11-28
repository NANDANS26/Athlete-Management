"""
Athlete Management Platform - Wearable Provider Registry
Central registry managing provider adapters and capability discovery.
"""

from typing import Dict, List, Any, Optional
from backend.app.integrations.base import BaseWearableProvider
from backend.app.integrations.adapters.strava import StravaAdapter
from backend.app.integrations.adapters.google_health import GoogleHealthAdapter


class ProviderRegistry:
    def __init__(self):
        self._providers: Dict[str, BaseWearableProvider] = {
            "strava": StravaAdapter(),
            "google_health": GoogleHealthAdapter(),
        }

    def get_provider(self, name: str) -> Optional[BaseWearableProvider]:
        return self._providers.get(name.lower())

    def list_providers(self) -> List[Dict[str, Any]]:
        return [
            {
                "id": "strava",
                "name": "Strava",
                "type": "oauth2",
                "isConfigured": self._providers["strava"].is_configured,
                "supportedCategories": ["activities", "gps_routes", "heart_rate", "workload"],
                "requiresMobileBridge": False,
            },
            {
                "id": "google_health",
                "name": "Google Health",
                "type": "oauth2",
                "isConfigured": self._providers["google_health"].is_configured,
                "supportedCategories": ["steps", "resting_heart_rate", "sleep", "activity_sessions"],
                "requiresMobileBridge": False,
            },
            {
                "id": "health_connect",
                "name": "Android Health Connect",
                "type": "mobile_bridge",
                "isConfigured": True,
                "supportedCategories": ["steps", "heart_rate", "sleep_sessions", "exercise_sessions"],
                "requiresMobileBridge": True,
            },
            {
                "id": "healthkit",
                "name": "Apple HealthKit",
                "type": "mobile_bridge",
                "isConfigured": True,
                "supportedCategories": ["workouts", "heart_rate_samples", "sleep_analysis", "distance"],
                "requiresMobileBridge": True,
            },
        ]


provider_registry = ProviderRegistry()
