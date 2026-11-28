"""
Athlete Management Platform - Scouting & Talent Discovery API
Enables recruiter search, shortlists, inquiries, and consent-gated athlete evaluation.
Strictly enforces Rule 7: recruiters cannot access sensitive health/injury details without active consent.
"""

from datetime import datetime, timedelta, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, func, or_

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.scouting import (
    ScoutingShortlist,
    ScoutingShortlistItem,
    AthleteRecruiterAccess,
    RecruitmentInquiry,
)
from backend.app.database.models.performance import PerformanceRecord
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException, BadRequestException

router = APIRouter(tags=["Scouting & Talent Discovery"])


# --- Schemas ---

class ShortlistCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ShortlistItemAdd(BaseModel):
    athlete_id: uuid.UUID
    notes: Optional[str] = None
    rating: Optional[float] = None


class ConsentGrantRequest(BaseModel):
    recruiter_id: uuid.UUID
    scope: str = "full"  # 'full', 'performance', 'medical', 'basic'
    access_level: Optional[str] = None  # Frontend alias
    expires_in_days: int = Field(30, ge=1, le=365)


class RecruitmentInquiryCreate(BaseModel):
    athlete_id: uuid.UUID
    subject: str
    message: str


# --- Endpoints ---

@router.get("/scouting/athletes")
def search_and_discover_athletes(
    q: Optional[str] = None,
    sport: Optional[str] = None,
    position: Optional[str] = None,
    country: Optional[str] = None,
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    Search athletes for recruiters and public scouting directory.
    Rule 7: Sensitive medical and recovery records are excluded from public discovery.
    """
    offset = (page - 1) * limit
    query = (
        select(AthleteProfile, User.full_name, User.email)
        .join(User, AthleteProfile.user_id == User.id)
        .where(User.is_active == True)
    )

    if q:
        query = query.where(
            or_(
                User.full_name.ilike(f"%{q}%"),
                AthleteProfile.sport.ilike(f"%{q}%"),
                AthleteProfile.position.ilike(f"%{q}%"),
                AthleteProfile.city.ilike(f"%{q}%"),
            )
        )
    if sport and sport.lower() != "all":
        query = query.where(AthleteProfile.sport.ilike(sport))
    if position and position.lower() != "all":
        query = query.where(AthleteProfile.position.ilike(position))
    if country:
        query = query.where(AthleteProfile.country.ilike(country))

    count_stmt = select(func.count()).select_from(query.subquery())
    total_count = db.scalar(count_stmt) or 0

    results = db.execute(query.order_by(AthleteProfile.created_at.desc()).offset(offset).limit(limit)).all()

    athletes_out = []
    for profile, name, email in results:
        athletes_out.append({
            "id": str(profile.id),
            "userId": str(profile.user_id),
            "name": name,
            "sport": profile.sport,
            "position": profile.position,
            "country": profile.country,
            "city": profile.city,
            "heightCm": profile.height_cm,
            "weightKg": profile.weight_kg,
            "height": profile.height_cm,
            "weight": profile.weight_kg,
            "experienceYears": profile.experience_years,
            "profileImageUrl": profile.profile_image_url,
            "image": profile.profile_image_url,
            "verificationStatus": profile.verification_status,
            "trainingIntensity": profile.training_intensity,
            "isFixture": profile.is_fixture,
        })

    return {
        "athletes": athletes_out,
        "page": page,
        "limit": limit,
        "total": total_count,
        "pages": (total_count + limit - 1) // limit,
    }


@router.get("/scouting/athletes/{athlete_id}")
def get_scouting_athlete_detail(
    athlete_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.get(AthleteProfile, athlete_id)
    if not profile:
        raise NotFoundException("Athlete not found")

    user = db.get(User, profile.user_id)

    # Check recruiter access consent
    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    has_full_consent = False
    if recruiter:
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
        if consent and consent.scope in ("full", "medical"):
            has_full_consent = True

    if current_user.id == profile.user_id:
        has_full_consent = True

    # Performance test records
    perf_records = db.scalars(
        select(PerformanceRecord)
        .where(PerformanceRecord.athlete_id == athlete_id)
        .order_by(desc(PerformanceRecord.test_date))
        .limit(20)
    ).all()

    formatted_tests = [
        {
            "id": str(r.id),
            "testName": r.test_name,
            "value": r.metric_value,
            "unit": r.unit,
            "recordedAt": r.test_date.isoformat(),
        }
        for r in perf_records
    ]

    return {
        "id": str(profile.id),
        "name": user.full_name if user else "Athlete",
        "sport": profile.sport,
        "position": profile.position,
        "country": profile.country,
        "city": profile.city,
        "heightCm": profile.height_cm,
        "weightKg": profile.weight_kg,
        "experienceYears": profile.experience_years,
        "bio": profile.bio,
        "profileImageUrl": profile.profile_image_url,
        "verificationStatus": profile.verification_status,
        "performanceRecords": formatted_tests,
        "hasFullConsent": has_full_consent,
        "medicalConditions": profile.medical_conditions if has_full_consent else None,
        "pastInjuries": profile.past_injuries if has_full_consent else None,
        "allergies": profile.allergies if has_full_consent else None,
    }


# --- Shortlist Endpoints ---

@router.get("/scouting/shortlists")
def list_my_shortlists(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter:
        return []

    shortlists = db.scalars(
        select(ScoutingShortlist).where(ScoutingShortlist.recruiter_id == recruiter.id)
    ).all()

    out = []
    for s in shortlists:
        item_count = db.scalar(
            select(func.count(ScoutingShortlistItem.id)).where(ScoutingShortlistItem.shortlist_id == s.id)
        ) or 0
        out.append({
            "id": str(s.id),
            "name": s.name,
            "description": s.description,
            "itemCount": item_count,
            "createdAt": s.created_at.isoformat(),
        })
    return out


@router.post("/scouting/shortlists", status_code=status.HTTP_201_CREATED)
def create_shortlist(
    payload: ShortlistCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter:
        recruiter = RecruiterProfile(user_id=current_user.id, organization="Independent")
        db.add(recruiter)
        db.flush()

    s = ScoutingShortlist(
        recruiter_id=recruiter.id,
        name=payload.name,
        description=payload.description,
    )
    db.add(s)
    db.commit()
    db.refresh(s)

    return {
        "id": str(s.id),
        "name": s.name,
        "description": s.description,
        "itemCount": 0,
    }


@router.get("/scouting/shortlists/{shortlist_id}")
def get_shortlist_detail(
    shortlist_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = db.get(ScoutingShortlist, shortlist_id)
    if not s:
        raise NotFoundException("Shortlist not found")

    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter or s.recruiter_id != recruiter.id:
        raise ForbiddenException("Unauthorized: You do not own this shortlist")

    items = db.execute(
        select(ScoutingShortlistItem, AthleteProfile, User.full_name)
        .join(AthleteProfile, ScoutingShortlistItem.athlete_id == AthleteProfile.id)
        .join(User, AthleteProfile.user_id == User.id)
        .where(ScoutingShortlistItem.shortlist_id == s.id)
        .order_by(desc(ScoutingShortlistItem.added_at))
    ).all()

    formatted_items = []
    for item, prof, athlete_name in items:
        formatted_items.append({
            "id": str(item.id),
            "athleteId": str(prof.id),
            "name": athlete_name,
            "sport": prof.sport,
            "position": prof.position,
            "notes": item.notes,
            "addedAt": item.added_at.isoformat(),
        })

    return {
        "id": str(s.id),
        "name": s.name,
        "description": s.description,
        "athletes": formatted_items,
    }


@router.post("/scouting/shortlists/{shortlist_id}/athletes", status_code=status.HTTP_201_CREATED)
def add_athlete_to_shortlist(
    shortlist_id: uuid.UUID,
    payload: ShortlistItemAdd,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = db.get(ScoutingShortlist, shortlist_id)
    if not s:
        raise NotFoundException("Shortlist not found")

    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter or s.recruiter_id != recruiter.id:
        raise ForbiddenException("Unauthorized: You do not own this shortlist")

    existing = db.scalars(
        select(ScoutingShortlistItem).where(
            ScoutingShortlistItem.shortlist_id == shortlist_id,
            ScoutingShortlistItem.athlete_id == payload.athlete_id,
        )
    ).first()

    if existing:
        return {"message": "Athlete already on shortlist", "id": str(existing.id)}

    item = ScoutingShortlistItem(
        shortlist_id=shortlist_id,
        athlete_id=payload.athlete_id,
        notes=payload.notes,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    return {"message": "Athlete added to shortlist", "id": str(item.id)}


@router.delete("/scouting/shortlists/{shortlist_id}/athletes/{athlete_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_athlete_from_shortlist(
    shortlist_id: uuid.UUID,
    athlete_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    s = db.get(ScoutingShortlist, shortlist_id)
    if not s:
        raise NotFoundException("Shortlist not found")

    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter or s.recruiter_id != recruiter.id:
        raise ForbiddenException("Unauthorized: You do not own this shortlist")

    item = db.scalars(
        select(ScoutingShortlistItem).where(
            ScoutingShortlistItem.shortlist_id == shortlist_id,
            ScoutingShortlistItem.athlete_id == athlete_id,
        )
    ).first()
    if item:
        db.delete(item)
        db.commit()
    return None


# --- Consent & Inquiries ---

@router.post("/consents", status_code=status.HTTP_201_CREATED)
def grant_recruiter_consent(
    payload: ConsentGrantRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    scope_val = payload.scope or payload.access_level or "full"
    expires = datetime.now(timezone.utc) + timedelta(days=payload.expires_in_days)
    consent = AthleteRecruiterAccess(
        athlete_id=profile.id,
        recruiter_id=payload.recruiter_id,
        scope=scope_val,
        status="approved",
        granted_at=datetime.now(timezone.utc),
        expires_at=expires,
    )
    db.add(consent)
    db.commit()
    db.refresh(consent)

    return {
        "id": str(consent.id),
        "scope": consent.scope,
        "status": consent.status,
        "expiresAt": consent.expires_at.isoformat(),
    }


@router.get("/consents")
def list_granted_consents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return []

    consents = db.execute(
        select(AthleteRecruiterAccess, RecruiterProfile, User.full_name)
        .join(RecruiterProfile, AthleteRecruiterAccess.recruiter_id == RecruiterProfile.id)
        .join(User, RecruiterProfile.user_id == User.id)
        .where(AthleteRecruiterAccess.athlete_id == profile.id)
        .order_by(desc(AthleteRecruiterAccess.created_at))
    ).all()

    return [
        {
            "id": str(c.id),
            "recruiterName": r_name,
            "organization": r_prof.organization,
            "scope": c.scope,
            "status": c.status,
            "grantedAt": c.granted_at.isoformat() if c.granted_at else None,
            "expiresAt": c.expires_at.isoformat() if c.expires_at else None,
        }
        for c, r_prof, r_name in consents
    ]


@router.post("/consents/{consent_id}/revoke")
def revoke_recruiter_consent(
    consent_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    consent = db.get(AthleteRecruiterAccess, consent_id)
    if not consent:
        raise NotFoundException("Consent record not found")

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile or consent.athlete_id != profile.id:
        raise ForbiddenException("Unauthorized to revoke this consent")

    consent.status = "revoked"
    consent.revoked_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Consent successfully revoked"}


@router.post("/recruitment/inquiries", status_code=status.HTTP_201_CREATED)
def send_recruitment_inquiry(
    payload: RecruitmentInquiryCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter:
        raise ForbiddenException("Only recruiters can submit recruitment inquiries")

    inquiry = RecruitmentInquiry(
        athlete_id=payload.athlete_id,
        recruiter_id=recruiter.id,
        status="sent",
        subject=payload.subject,
        message=payload.message,
    )
    db.add(inquiry)
    db.commit()
    db.refresh(inquiry)

    return {
        "id": str(inquiry.id),
        "status": inquiry.status,
        "subject": inquiry.subject,
        "createdAt": inquiry.created_at.isoformat(),
    }


@router.get("/recruitment/inquiries")
def list_recruitment_inquiries(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    athlete = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()

    query = select(RecruitmentInquiry)
    if athlete:
        query = query.where(RecruitmentInquiry.athlete_id == athlete.id)
    elif recruiter:
        query = query.where(RecruitmentInquiry.recruiter_id == recruiter.id)
    else:
        return []

    inquiries = db.scalars(query.order_by(desc(RecruitmentInquiry.created_at))).all()

    return [
        {
            "id": str(i.id),
            "athleteId": str(i.athlete_id),
            "recruiterId": str(i.recruiter_id),
            "status": i.status,
            "subject": i.subject,
            "message": i.message,
            "createdAt": i.created_at.isoformat(),
        }
        for i in inquiries
    ]
