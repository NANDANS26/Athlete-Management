"""
Athlete Management Platform - Health & Readiness Endpoints
"""

from datetime import datetime, timezone
from fastapi import APIRouter, status, Response
from backend.app.core.config import settings
from backend.app.database.session import check_db_health

router = APIRouter(prefix="/health", tags=["Health & Diagnostics"])


@router.get("", status_code=status.HTTP_200_OK)
@router.get("/live", status_code=status.HTTP_200_OK)
def get_liveness():
    """Liveness probe indicating application process is responding."""
    return {
        "status": "online",
        "app": settings.APP_NAME,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/ready", status_code=status.HTTP_200_OK)
def get_readiness(response: Response):
    """Readiness probe checking database connectivity and core services."""
    db_status = check_db_health()
    is_ready = db_status.get("connected", False)

    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "ready": is_ready,
        "database": db_status,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
