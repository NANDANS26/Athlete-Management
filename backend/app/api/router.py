"""
Athlete Management Platform - Central API Router
Mounts v1 endpoints under standard prefix.
"""

from fastapi import APIRouter
from backend.app.api.v1.endpoints import health, auth

api_router = APIRouter()

api_router.include_router(health.router)
api_router.include_router(auth.router)
