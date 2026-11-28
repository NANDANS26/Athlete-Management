"""
Athlete Management Platform - Sports and Catalogs API
Endpoints for sports, positions, performance test definitions, and exercise catalog.
"""

from typing import List, Optional
import uuid
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session
from sqlalchemy import select

from backend.app.database.session import get_db
from backend.app.database.models.sport import Sport, SportPosition
from backend.app.database.models.performance import PerformanceTest
from backend.app.database.models.training import ExerciseCatalog
from backend.app.core.exceptions import NotFoundException

router = APIRouter(tags=["Sports & Catalogs"])


# --- Schemas ---

class SportPositionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    sport_id: int
    name: str
    code: Optional[str] = None
    description: Optional[str] = None


class SportOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    category: str
    description: Optional[str] = None


class PerformanceTestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    code: str
    category: str
    unit: str
    description: Optional[str] = None


class ExerciseCatalogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    category: str
    target_muscle_group: Optional[str] = None
    equipment: Optional[str] = None
    description: Optional[str] = None


# --- Endpoints ---

@router.get("/sports", response_model=List[SportOut])
def list_sports(
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List all sports available in the platform catalog."""
    query = select(Sport)
    if category:
        query = query.where(Sport.category == category)
    query = query.order_by(Sport.name)
    results = db.scalars(query).all()
    return results


@router.get("/sports/{sport_id}/positions", response_model=List[SportPositionOut])
def list_sport_positions(
    sport_id: int,
    db: Session = Depends(get_db),
):
    """List all positions for a given sport."""
    sport = db.get(Sport, sport_id)
    if not sport:
        raise NotFoundException("Sport not found")
    
    positions = db.scalars(
        select(SportPosition).where(SportPosition.sport_id == sport_id).order_by(SportPosition.name)
    ).all()
    return positions


@router.get("/performance-tests", response_model=List[PerformanceTestOut])
def list_performance_tests(
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List standard athletic performance test definitions."""
    query = select(PerformanceTest)
    if category:
        query = query.where(PerformanceTest.category == category)
    query = query.order_by(PerformanceTest.category, PerformanceTest.name)
    return db.scalars(query).all()


@router.get("/exercises", response_model=List[ExerciseCatalogOut])
def list_exercises(
    category: Optional[str] = None,
    db: Session = Depends(get_db),
):
    """List exercises from the exercise library."""
    query = select(ExerciseCatalog)
    if category:
        query = query.where(ExerciseCatalog.category == category)
    query = query.order_by(ExerciseCatalog.name)
    return db.scalars(query).all()
