"""
Athlete Management Platform - Performance API
Handles athletic test records, physical benchmarks, and progress tracking.
"""

from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, func, or_

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.scouting import AthleteRecruiterAccess
from backend.app.database.models.performance import PerformanceTest, PerformanceRecord, PerformanceBenchmark
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException

router = APIRouter(prefix="/performance", tags=["Performance Tracking"])


def check_athlete_access(athlete_id: uuid.UUID, current_user: User, db: Session) -> None:
    """Verifies that the current user owns the athlete profile, has admin access, or has active recruiter consent."""
    if "admin" in current_user.role_names:
        return

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if profile and profile.id == athlete_id:
        return

    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter:
        raise ForbiddenException("Unauthorized: You do not have permission to access this athlete's performance data")

    consent = db.scalars(
        select(AthleteRecruiterAccess).where(
            AthleteRecruiterAccess.athlete_id == athlete_id,
            AthleteRecruiterAccess.recruiter_id == recruiter.id,
            AthleteRecruiterAccess.status == "approved",
            or_(
                AthleteRecruiterAccess.expires_at.is_(None),
                AthleteRecruiterAccess.expires_at > datetime.now(timezone.utc),
            ),
        )
    ).first()
    if not consent or consent.scope not in ("full", "performance"):
        raise ForbiddenException("Consent required: You do not have active approved consent to view this athlete's performance data")


# --- Schemas ---

class PerformanceRecordCreate(BaseModel):
    test_id: Optional[int] = None
    test_name: str
    metric_value: float
    unit: str
    test_date: Optional[datetime] = None
    source: Optional[str] = "manual"
    notes: Optional[str] = None


class PerformanceRecordUpdate(BaseModel):
    metric_value: Optional[float] = None
    unit: Optional[str] = None
    notes: Optional[str] = None


class PerformanceRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    athlete_id: uuid.UUID
    test_id: Optional[int] = None
    test_name: str
    metric_value: float
    value: float  # Alias for frontend
    unit: str
    test_date: datetime
    recorded_at: datetime  # Alias for frontend
    source: str
    verified: bool
    notes: Optional[str] = None


# --- Endpoints ---

@router.post("/records", response_model=PerformanceRecordOut, status_code=status.HTTP_201_CREATED)
def create_performance_record(
    payload: PerformanceRecordCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found for user")

    rec = PerformanceRecord(
        athlete_id=profile.id,
        test_id=payload.test_id,
        test_name=payload.test_name,
        metric_value=payload.metric_value,
        unit=payload.unit,
        test_date=payload.test_date or datetime.now(timezone.utc),
        source=payload.source or "manual",
        verified=False,
        notes=payload.notes,
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)

    return PerformanceRecordOut(
        id=rec.id,
        athlete_id=rec.athlete_id,
        test_id=rec.test_id,
        test_name=rec.test_name,
        metric_value=rec.metric_value,
        value=rec.metric_value,
        unit=rec.unit,
        test_date=rec.test_date,
        recorded_at=rec.test_date,
        source=rec.source,
        verified=rec.verified,
        notes=rec.notes,
    )


@router.get("/records", response_model=List[PerformanceRecordOut])
def list_performance_records(
    athlete_id: Optional[uuid.UUID] = None,
    test_name: Optional[str] = None,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not athlete_id:
        profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
        if not profile:
            return []
        athlete_id = profile.id
    else:
        check_athlete_access(athlete_id, current_user, db)

    query = select(PerformanceRecord).where(PerformanceRecord.athlete_id == athlete_id)

    if test_name:
        query = query.where(PerformanceRecord.test_name.ilike(f"%{test_name}%"))

    query = query.order_by(desc(PerformanceRecord.test_date)).limit(limit).offset(offset)
    results = db.scalars(query).all()

    return [
        PerformanceRecordOut(
            id=rec.id,
            athlete_id=rec.athlete_id,
            test_id=rec.test_id,
            test_name=rec.test_name,
            metric_value=rec.metric_value,
            value=rec.metric_value,
            unit=rec.unit,
            test_date=rec.test_date,
            recorded_at=rec.test_date,
            source=rec.source,
            verified=rec.verified,
            notes=rec.notes,
        )
        for rec in results
    ]


@router.get("/records/{record_id}", response_model=PerformanceRecordOut)
def get_performance_record(
    record_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(PerformanceRecord, record_id)
    if not rec:
        raise NotFoundException("Performance record not found")

    check_athlete_access(rec.athlete_id, current_user, db)

    return PerformanceRecordOut(
        id=rec.id,
        athlete_id=rec.athlete_id,
        test_id=rec.test_id,
        test_name=rec.test_name,
        metric_value=rec.metric_value,
        value=rec.metric_value,
        unit=rec.unit,
        test_date=rec.test_date,
        recorded_at=rec.test_date,
        source=rec.source,
        verified=rec.verified,
        notes=rec.notes,
    )


@router.patch("/records/{record_id}", response_model=PerformanceRecordOut)
def update_performance_record(
    record_id: uuid.UUID,
    payload: PerformanceRecordUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(PerformanceRecord, record_id)
    if not rec:
        raise NotFoundException("Performance record not found")

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile or rec.athlete_id != profile.id:
        raise ForbiddenException("Cannot modify performance record belonging to another athlete")

    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(rec, k, v)

    db.commit()
    db.refresh(rec)

    return PerformanceRecordOut(
        id=rec.id,
        athlete_id=rec.athlete_id,
        test_id=rec.test_id,
        test_name=rec.test_name,
        metric_value=rec.metric_value,
        value=rec.metric_value,
        unit=rec.unit,
        test_date=rec.test_date,
        recorded_at=rec.test_date,
        source=rec.source,
        verified=rec.verified,
        notes=rec.notes,
    )


@router.delete("/records/{record_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_performance_record(
    record_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rec = db.get(PerformanceRecord, record_id)
    if not rec:
        raise NotFoundException("Performance record not found")

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile or rec.athlete_id != profile.id:
        raise ForbiddenException("Cannot delete performance record belonging to another athlete")

    db.delete(rec)
    db.commit()
    return None


@router.get("/summary")
def get_performance_summary(
    athlete_id: Optional[uuid.UUID] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not athlete_id:
        profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
        if not profile:
            return {"tests": [], "recentRecords": [], "totalRecords": 0}
        athlete_id = profile.id
    else:
        check_athlete_access(athlete_id, current_user, db)

    all_records = db.scalars(
        select(PerformanceRecord)
        .where(PerformanceRecord.athlete_id == athlete_id)
        .order_by(desc(PerformanceRecord.test_date))
    ).all()

    pb_map: Dict[str, Dict[str, Any]] = {}
    for r in all_records:
        if r.test_name not in pb_map:
            pb_map[r.test_name] = {
                "testName": r.test_name,
                "unit": r.unit,
                "bestValue": r.metric_value,
                "latestValue": r.metric_value,
                "latestDate": r.test_date.isoformat(),
                "historyCount": 1,
            }
        else:
            entry = pb_map[r.test_name]
            entry["historyCount"] += 1
            if r.metric_value > entry["bestValue"]:
                entry["bestValue"] = r.metric_value

    recent_records = [
        {
            "id": str(r.id),
            "testName": r.test_name,
            "value": r.metric_value,
            "unit": r.unit,
            "date": r.test_date.isoformat(),
            "source": r.source,
            "verified": r.verified,
        }
        for r in all_records[:10]
    ]

    return {
        "athleteId": str(athlete_id),
        "totalRecords": len(all_records),
        "personalBests": list(pb_map.values()),
        "recentRecords": recent_records,
    }


@router.get("/progress")
def get_performance_progress(
    test_name: str,
    athlete_id: Optional[uuid.UUID] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if not athlete_id:
        profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
        if not profile:
            return {"timeline": []}
        athlete_id = profile.id
    else:
        check_athlete_access(athlete_id, current_user, db)

    records = db.scalars(
        select(PerformanceRecord)
        .where(
            PerformanceRecord.athlete_id == athlete_id,
            PerformanceRecord.test_name == test_name,
        )
        .order_by(PerformanceRecord.test_date.asc())
    ).all()

    timeline = [
        {
            "date": r.test_date.strftime("%Y-%m-%d"),
            "value": r.metric_value,
            "unit": r.unit,
            "notes": r.notes,
        }
        for r in records
    ]

    return {
        "testName": test_name,
        "unit": records[0].unit if records else "",
        "timeline": timeline,
    }
