"""
Athlete Management Platform - Nutrition & Hydration API
Endpoints for meal logging, hydration tracking, macronutrient analysis, and dietary targets.
"""

from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, func

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.nutrition import (
    NutritionMeal,
    HydrationLog,
    NutritionGoal,
    FoodCatalog,
)
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException

router = APIRouter(prefix="/nutrition", tags=["Nutrition & Hydration"])


# --- Schemas ---

class MealCreate(BaseModel):
    meal_type: str = "Lunch"
    name: Optional[str] = None
    food_name: Optional[str] = None
    calories: Optional[float] = 0.0
    protein_grams: Optional[float] = 0.0
    protein_g: Optional[float] = None
    carbs_grams: Optional[float] = 0.0
    carbs_g: Optional[float] = None
    fat_grams: Optional[float] = 0.0
    fats_g: Optional[float] = None
    meal_date: Optional[datetime] = None
    notes: Optional[str] = None


class HydrationCreate(BaseModel):
    amount_ml: Optional[float] = None
    volume_ml: Optional[float] = None
    source: Optional[str] = "water"


# --- Endpoints ---

@router.post("/meals", status_code=status.HTTP_201_CREATED)
def log_meal(
    payload: MealCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    food_title = payload.food_name or payload.name or "Meal"
    pro = payload.protein_g if payload.protein_g is not None else (payload.protein_grams or 0.0)
    carb = payload.carbs_g if payload.carbs_g is not None else (payload.carbs_grams or 0.0)
    fat = payload.fats_g if payload.fats_g is not None else (payload.fat_grams or 0.0)

    meal = NutritionMeal(
        athlete_id=profile.id,
        meal_type=payload.meal_type,
        food_name=food_title,
        calories=payload.calories or 0.0,
        protein_g=pro,
        carbs_g=carb,
        fats_g=fat,
        meal_date=payload.meal_date or datetime.now(timezone.utc),
        notes=payload.notes,
    )
    db.add(meal)
    db.commit()
    db.refresh(meal)

    return {
        "id": str(meal.id),
        "name": meal.food_name,
        "foodName": meal.food_name,
        "mealType": meal.meal_type,
        "mealDate": meal.meal_date.isoformat(),
        "calories": meal.calories,
        "proteinGrams": meal.protein_g,
        "proteinG": meal.protein_g,
        "carbsGrams": meal.carbs_g,
        "carbsG": meal.carbs_g,
        "fatGrams": meal.fats_g,
        "fatsG": meal.fats_g,
    }


@router.get("/meals")
def list_meals(
    date_str: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return []

    query = (
        select(NutritionMeal)
        .where(NutritionMeal.athlete_id == profile.id)
        .order_by(desc(NutritionMeal.meal_date))
    )

    if date_str:
        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
            query = query.where(func.date(NutritionMeal.meal_date) == target_date)
        except ValueError:
            pass

    meals = db.scalars(query.limit(50)).all()
    return [
        {
            "id": str(m.id),
            "name": m.food_name,
            "foodName": m.food_name,
            "mealType": m.meal_type,
            "mealDate": m.meal_date.isoformat(),
            "calories": m.calories,
            "proteinGrams": m.protein_g,
            "carbsGrams": m.carbs_g,
            "fatGrams": m.fats_g,
            "notes": m.notes,
        }
        for m in meals
    ]


@router.delete("/meals/{meal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meal(
    meal_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meal = db.get(NutritionMeal, meal_id)
    if not meal:
        raise NotFoundException("Meal record not found")

    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile or meal.athlete_id != profile.id:
        raise ForbiddenException("Unauthorized to delete this meal")

    db.delete(meal)
    db.commit()
    return None


@router.post("/hydration", status_code=status.HTTP_201_CREATED)
def log_hydration(
    payload: HydrationCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        raise NotFoundException("Athlete profile not found")

    vol = payload.volume_ml if payload.volume_ml is not None else (payload.amount_ml or 250.0)

    hyd = HydrationLog(
        athlete_id=profile.id,
        volume_ml=vol,
        recorded_at=datetime.now(timezone.utc),
    )
    db.add(hyd)
    db.commit()
    db.refresh(hyd)

    return {
        "id": str(hyd.id),
        "amountMl": hyd.volume_ml,
        "volumeMl": hyd.volume_ml,
        "recordedAt": hyd.recorded_at.isoformat(),
    }


@router.get("/daily-summary")
def get_daily_nutrition_summary(
    date_str: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    profile = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    if not profile:
        return {
            "calories": {"current": 0, "target": 2500},
            "protein": {"current": 0, "target": 150},
            "carbs": {"current": 0, "target": 300},
            "fat": {"current": 0, "target": 70},
            "water": {"current": 0, "target": 3500},
        }

    target_date = datetime.now(timezone.utc).date()
    if date_str:
        try:
            target_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            pass

    meals = db.scalars(
        select(NutritionMeal)
        .where(
            NutritionMeal.athlete_id == profile.id,
            func.date(NutritionMeal.meal_date) == target_date,
        )
    ).all()

    hyd_logs = db.scalars(
        select(HydrationLog)
        .where(
            HydrationLog.athlete_id == profile.id,
            func.date(HydrationLog.recorded_at) == target_date,
        )
    ).all()

    total_cals = sum(m.calories or 0 for m in meals)
    total_protein = sum(m.protein_g or 0 for m in meals)
    total_carbs = sum(m.carbs_g or 0 for m in meals)
    total_fat = sum(m.fats_g or 0 for m in meals)
    total_water = sum(h.volume_ml or 0 for h in hyd_logs)

    goal = db.scalars(
        select(NutritionGoal).where(NutritionGoal.athlete_id == profile.id)
    ).first()

    target_cals = goal.daily_calories if goal else 2500.0
    target_pro = goal.daily_protein_g if goal else 150.0
    target_carb = goal.daily_carbs_g if goal else 300.0
    target_fat = goal.daily_fats_g if goal else 70.0
    target_water = goal.daily_water_ml if goal else 3500.0

    return {
        "date": target_date.isoformat(),
        "calories": {"current": round(total_cals, 1), "target": target_cals},
        "protein": {"current": round(total_protein, 1), "target": target_pro},
        "carbs": {"current": round(total_carbs, 1), "target": target_carb},
        "fat": {"current": round(total_fat, 1), "target": target_fat},
        "water": {"current": round(total_water, 1), "target": target_water},
        "mealCount": len(meals),
    }
