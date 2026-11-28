"""
Athlete Management Platform - Central API Router
Mounts all v1 endpoints under standard /v1 prefix.
"""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import (
    health,
    auth,
    users,
    sports,
    performance,
    training,
    nutrition,
    athlete_health,
    scouting,
    contracts,
    notifications,
    ai,
    integrations,
    analytics,
)

api_router = APIRouter()

# System and Auth
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)

# Core Catalogs & Domain Modules
api_router.include_router(sports.router)
api_router.include_router(performance.router)
api_router.include_router(training.router)
api_router.include_router(nutrition.router)
api_router.include_router(athlete_health.router)
api_router.include_router(scouting.router)
api_router.include_router(contracts.router)
api_router.include_router(notifications.router)
api_router.include_router(ai.router)
api_router.include_router(integrations.router)
api_router.include_router(analytics.router)
