"""
Athlete Management Platform - Contracts API
Endpoints for athlete representation, NIL, team agreements, and milestone tracking.
"""

from datetime import datetime, date, timezone
from typing import List, Optional, Dict, Any
import uuid
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session
from sqlalchemy import select, desc, or_

from backend.app.database.session import get_db
from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.contract import Contract, ContractEvent
from backend.app.core.dependencies import get_current_user
from backend.app.core.exceptions import NotFoundException, ForbiddenException

router = APIRouter(prefix="/contracts", tags=["Contracts & Representation"])


# --- Schemas ---

class ContractCreate(BaseModel):
    athlete_id: uuid.UUID
    title: str
    contract_type: str = "professional"  # professional, scholarship, endorsement
    salary: Optional[float] = 50000.0
    value: Optional[float] = None  # Frontend alias
    currency: Optional[str] = "USD"
    duration_months: Optional[int] = 24
    bonuses_included: Optional[bool] = True
    terms_text: Optional[str] = None


class ContractUpdate(BaseModel):
    status: Optional[str] = None  # draft, sent, negotiating, accepted, rejected, cancelled
    salary: Optional[float] = None
    terms_text: Optional[str] = None


# --- Endpoints ---

@router.post("", status_code=status.HTTP_201_CREATED)
def create_contract(
    payload: ContractCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()
    if not recruiter:
        raise ForbiddenException("Only recruiters/agents can create contracts")

    athlete = db.get(AthleteProfile, payload.athlete_id)
    if not athlete:
        raise NotFoundException("Athlete profile not found")

    sal = payload.value if payload.value is not None else (payload.salary or 50000.0)

    contract = Contract(
        athlete_id=athlete.id,
        recruiter_id=recruiter.id,
        title=payload.title,
        contract_type=payload.contract_type,
        status="sent",
        salary=sal,
        currency=payload.currency or "USD",
        duration_months=payload.duration_months or 24,
        bonuses_included=payload.bonuses_included if payload.bonuses_included is not None else True,
        terms_text=payload.terms_text,
    )
    db.add(contract)
    db.flush()

    event = ContractEvent(
        contract_id=contract.id,
        actor_user_id=current_user.id,
        event_type="created",
        notes="Contract offer generated and dispatched",
    )
    db.add(event)
    db.commit()
    db.refresh(contract)

    return {
        "id": str(contract.id),
        "title": contract.title,
        "type": contract.contract_type,
        "status": contract.status,
        "salary": contract.salary,
        "value": contract.salary,
        "currency": contract.currency,
        "createdAt": contract.created_at.isoformat(),
    }


@router.get("")
def list_contracts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    athlete = db.scalars(select(AthleteProfile).where(AthleteProfile.user_id == current_user.id)).first()
    recruiter = db.scalars(select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)).first()

    query = select(Contract)
    if athlete:
        query = query.where(Contract.athlete_id == athlete.id)
    elif recruiter:
        query = query.where(Contract.recruiter_id == recruiter.id)
    else:
        return []

    contracts = db.scalars(query.order_by(desc(Contract.created_at))).all()

    return [
        {
            "id": str(c.id),
            "title": c.title,
            "contractType": c.contract_type,
            "type": c.contract_type,
            "status": c.status,
            "salary": c.salary,
            "valueAmount": c.salary,
            "value": c.salary,
            "currency": c.currency,
            "durationMonths": c.duration_months,
            "bonusesIncluded": c.bonuses_included,
            "createdAt": c.created_at.isoformat(),
        }
        for c in contracts
    ]


@router.get("/{contract_id}")
def get_contract_detail(
    contract_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.get(Contract, contract_id)
    if not c:
        raise NotFoundException("Contract not found")

    events = db.scalars(
        select(ContractEvent).where(ContractEvent.contract_id == c.id).order_by(ContractEvent.created_at.asc())
    ).all()

    return {
        "id": str(c.id),
        "title": c.title,
        "contractType": c.contract_type,
        "status": c.status,
        "salary": c.salary,
        "value": c.salary,
        "currency": c.currency,
        "durationMonths": c.duration_months,
        "bonusesIncluded": c.bonuses_included,
        "termsText": c.terms_text,
        "events": [
            {
                "id": str(e.id),
                "eventType": e.event_type,
                "notes": e.notes,
                "createdAt": e.created_at.isoformat(),
            }
            for e in events
        ],
    }


@router.patch("/{contract_id}")
def update_contract(
    contract_id: uuid.UUID,
    payload: ContractUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    c = db.get(Contract, contract_id)
    if not c:
        raise NotFoundException("Contract not found")

    old_status = c.status
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(c, k, v)

    if payload.status and payload.status != old_status:
        ev = ContractEvent(
            contract_id=c.id,
            actor_user_id=current_user.id,
            event_type="status_change",
            notes=f"Status transitioned from {old_status} to {payload.status}",
        )
        db.add(ev)

    db.commit()
    db.refresh(c)
    return {"message": "Contract updated", "status": c.status}
