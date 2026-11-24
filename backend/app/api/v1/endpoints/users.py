"""
Athlete Management Platform - Users, Athlete Profiles, and Recruiter Profiles API
"""

from datetime import datetime, timezone
from typing import Optional, List
import uuid
from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.core.dependencies import get_current_user, require_athlete, require_recruiter
from backend.app.core.exceptions import NotFoundException, ForbiddenException

router = APIRouter(tags=["Users & Profiles"])


class UserUpdateSchema(BaseModel):
    full_name: Optional[str] = None


class AthleteProfileUpdateSchema(BaseModel):
    sport: Optional[str] = None
    position: Optional[str] = None
    gender: Optional[str] = None
    height_cm: Optional[float] = None
    weight_kg: Optional[float] = None
    body_fat: Optional[float] = None
    muscle_mass: Optional[float] = None
    resting_heart_rate: Optional[int] = None
    sleep_hours: Optional[float] = None
    country: Optional[str] = None
    city: Optional[str] = None
    profile_image_url: Optional[str] = None
    bio: Optional[str] = None
    experience_years: Optional[int] = None
    past_injuries: Optional[str] = None
    medical_conditions: Optional[str] = None
    allergies: Optional[str] = None
    training_goal: Optional[str] = None
    training_intensity: Optional[str] = None
    diet_type: Optional[str] = None
    water_intake_liters: Optional[float] = None
    eating_habits: Optional[str] = None
    takes_supplements: Optional[bool] = None
    supplement_list: Optional[str] = None
    journey_start_date: Optional[str] = None
    preferred_training_time: Optional[str] = None
    schedule_set: Optional[bool] = None
    onboarding_completed: Optional[bool] = None


class RecruiterProfileUpdateSchema(BaseModel):
    organization: Optional[str] = None
    designation: Optional[str] = None
    organization_type: Optional[str] = None
    recruiter_type: Optional[str] = None
    sport_specialization: Optional[str] = None
    experience_years: Optional[int] = None
    age_group: Optional[str] = None
    region: Optional[str] = None
    phone: Optional[str] = None
    goals: Optional[str] = None
    profile_complete: Optional[bool] = None


# --- User Endpoints ---

@router.get("/users/me")
def get_current_user_account(current_user: User = Depends(get_current_user)):
    return {
        "id": str(current_user.id),
        "email": current_user.email,
        "full_name": current_user.full_name,
        "roles": current_user.role_names,
        "is_active": current_user.is_active,
        "is_verified": current_user.is_verified,
        "created_at": current_user.created_at.isoformat(),
    }


@router.patch("/users/me")
def update_current_user_account(
    req: UserUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if req.full_name is not None:
        current_user.full_name = req.full_name.strip()
    db.add(current_user)
    db.commit()
    return {"message": "Account updated successfully"}


# --- Athlete Endpoints ---

@router.get("/athletes/me")
def get_my_athlete_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(AthleteProfile).filter(AthleteProfile.user_id == current_user.id).first()
    if not profile:
        # Create default profile if missing
        profile = AthleteProfile(user_id=current_user.id, sport="Unspecified")
        db.add(profile)
        db.commit()
        db.refresh(profile)

    return {
        "id": str(profile.id),
        "user_id": str(profile.user_id),
        "name": current_user.full_name,
        "fullName": current_user.full_name,
        "email": current_user.email,
        "sport": profile.sport,
        "position": profile.position,
        "date_of_birth": profile.date_of_birth.isoformat() if profile.date_of_birth else None,
        "gender": profile.gender,
        "height_cm": profile.height_cm,
        "weight_kg": profile.weight_kg,
        "height": profile.height_cm,
        "weight": profile.weight_kg,
        "bodyFat": profile.body_fat,
        "muscleMass": profile.muscle_mass,
        "restingHeartRate": profile.resting_heart_rate,
        "sleepHours": profile.sleep_hours,
        "country": profile.country,
        "city": profile.city,
        "profile_image_url": profile.profile_image_url,
        "image": profile.profile_image_url,
        "bio": profile.bio,
        "fitnessLevel": f"{profile.experience_years} years" if profile.experience_years else "Intermediate",
        "experience": profile.experience_years,
        "pastInjuries": profile.past_injuries,
        "medicalConditions": profile.medical_conditions,
        "allergies": profile.allergies,
        "trainingGoal": profile.training_goal,
        "trainingIntensity": profile.training_intensity,
        "dietType": profile.diet_type,
        "waterIntake": profile.water_intake_liters,
        "eatingHabits": profile.eating_habits,
        "takesSupplements": profile.takes_supplements,
        "supplementList": profile.supplement_list,
        "journeyStartDate": profile.journey_start_date,
        "preferredTrainingTime": profile.preferred_training_time,
        "scheduleSet": profile.schedule_set,
        "onboardingCompleted": profile.onboarding_completed,
        "verification_status": profile.verification_status,
    }


@router.patch("/athletes/me")
def update_my_athlete_profile(
    req: AthleteProfileUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(AthleteProfile).filter(AthleteProfile.user_id == current_user.id).first()
    if not profile:
        profile = AthleteProfile(user_id=current_user.id, sport=req.sport or "Unspecified")
        db.add(profile)

    update_data = req.model_dump(exclude_unset=True)
    for key, val in update_data.items():
        if hasattr(profile, key):
            setattr(profile, key, val)

    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Athlete profile updated successfully"}


@router.get("/athletes/{athlete_id}")
def get_athlete_profile_by_id(
    athlete_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(AthleteProfile).filter(AthleteProfile.id == athlete_id).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    user = db.query(User).filter(User.id == profile.user_id).first()

    # Public athletic summary (Rule 7: Sensitive medical and health fields masked unless owner)
    is_owner = (current_user.id == profile.user_id)
    return {
        "id": str(profile.id),
        "name": user.full_name if user else "Athlete",
        "sport": profile.sport,
        "position": profile.position,
        "country": profile.country,
        "city": profile.city,
        "height_cm": profile.height_cm,
        "weight_kg": profile.weight_kg,
        "experience_years": profile.experience_years,
        "bio": profile.bio,
        "profile_image_url": profile.profile_image_url,
        "verification_status": profile.verification_status,
        "past_injuries": profile.past_injuries if is_owner else None,
        "medical_conditions": profile.medical_conditions if is_owner else None,
        "allergies": profile.allergies if is_owner else None,
    }


# --- Recruiter Endpoints ---

@router.get("/recruiters/me")
def get_my_recruiter_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(RecruiterProfile).filter(RecruiterProfile.user_id == current_user.id).first()
    if not profile:
        profile = RecruiterProfile(user_id=current_user.id, organization="Independent")
        db.add(profile)
        db.commit()
        db.refresh(profile)

    return {
        "id": str(profile.id),
        "user_id": str(profile.user_id),
        "fullName": current_user.full_name,
        "email": current_user.email,
        "organization": profile.organization,
        "designation": profile.designation,
        "organization_type": profile.organization_type,
        "recruiter_type": profile.recruiter_type,
        "sportSpecialization": profile.sport_specialization,
        "sport_specialization": profile.sport_specialization,
        "experience": profile.experience_years,
        "experience_years": profile.experience_years,
        "age_group": profile.age_group,
        "region": profile.region,
        "phone": profile.phone,
        "goals": profile.goals,
        "verification_status": profile.verification_status,
        "profileComplete": profile.profile_complete,
        "profile_complete": profile.profile_complete,
    }


@router.patch("/recruiters/me")
def update_my_recruiter_profile(
    req: RecruiterProfileUpdateSchema,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.query(RecruiterProfile).filter(RecruiterProfile.user_id == current_user.id).first()
    if not profile:
        profile = RecruiterProfile(user_id=current_user.id, organization=req.organization or "Independent")
        db.add(profile)

    update_data = req.model_dump(exclude_unset=True)
    for key, val in update_data.items():
        if hasattr(profile, key):
            setattr(profile, key, val)

    profile.updated_at = datetime.now(timezone.utc)
    db.commit()
    return {"message": "Recruiter profile updated successfully"}
