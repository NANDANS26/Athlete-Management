"""
Athlete Management Platform - Centralized Authorization & Audit Service
Enforces fine-grained role-based access control (RBAC), coach-athlete roster verification,
granular recruiter consent boundaries, and administrative audit logging.
"""

from datetime import datetime, timezone
from typing import Optional, List
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import select, or_

from backend.app.database.models.user import User
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.scouting import AthleteRecruiterAccess
from backend.app.database.models.organization import OrganizationMembership
from backend.app.database.models.audit import AuditLog
from backend.app.core.exceptions import ForbiddenException, NotFoundException


COACH_ROLES = ["coach", "head_coach", "assistant_coach", "director"]


def log_audit_event(
    db: Session,
    actor_user_id: Optional[uuid.UUID],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    metadata_: Optional[dict] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Record an immutable security or administrative access event into audit_logs."""
    entry = AuditLog(
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id else None,
        metadata_=metadata_ or {},
        ip_address=ip_address,
        created_at=datetime.now(timezone.utc),
    )
    db.add(entry)
    db.commit()
    return entry


def verify_coach_athlete_roster_access(
    db: Session,
    coach_user_id: uuid.UUID,
    athlete_user_id: uuid.UUID,
) -> bool:
    """
    Verifies that a coach and an athlete share an active organization/team roster assignment.
    A coach role alone NEVER grants global access across all athletes.
    
    Both the coach and athlete must have:
    1. Active OrganizationMembership records (is_active == True)
    2. Belonging to the exact same organization_id
    3. Coach having an active coaching role in that organization
    """
    coach_orgs = db.scalars(
        select(OrganizationMembership.organization_id).where(
            OrganizationMembership.user_id == coach_user_id,
            OrganizationMembership.is_active == True,
            OrganizationMembership.role_in_org.in_(COACH_ROLES),
        )
    ).all()

    if not coach_orgs:
        return False

    # Check whether the athlete belongs to any of the coach's active organizations
    roster_match = db.scalars(
        select(OrganizationMembership).where(
            OrganizationMembership.user_id == athlete_user_id,
            OrganizationMembership.organization_id.in_(coach_orgs),
            OrganizationMembership.is_active == True,
        )
    ).first()

    return roster_match is not None


def check_athlete_resource_access(
    athlete_id: uuid.UUID,
    current_user: User,
    db: Session,
    resource_scope: str = "performance",
    client_ip: Optional[str] = None,
) -> None:
    """
    Centralized authorization guard for athlete resources (performance, training, analytics).
    
    Authorization hierarchy:
    1. Athlete profile owner: full access to own data.
    2. Platform administrator (admin role): authorized with mandatory audit logging.
    3. Assigned team coach: verified against active organization roster (cannot access other rosters).
    4. Scouting recruiter: verified against active, approved, unexpired AthleteRecruiterAccess consent.
    5. All other requests: 403 Forbidden.
    """
    athlete = db.get(AthleteProfile, athlete_id)
    if not athlete:
        raise NotFoundException("Athlete profile not found")

    user_roles = current_user.role_names

    # 1. Athlete owner access
    if athlete.user_id == current_user.id:
        return

    # 2. Administrative access with mandatory audit logging
    if "admin" in user_roles:
        log_audit_event(
            db=db,
            actor_user_id=current_user.id,
            action="ADMIN_INSPECT_ATHLETE_RESOURCE",
            resource_type=resource_scope,
            resource_id=str(athlete_id),
            metadata_={
                "admin_email": current_user.email,
                "athlete_id": str(athlete_id),
                "scope": resource_scope,
            },
            ip_address=client_ip,
        )
        return

    # 3. Coach roster access
    if "coach" in user_roles:
        is_assigned = verify_coach_athlete_roster_access(
            db=db,
            coach_user_id=current_user.id,
            athlete_user_id=athlete.user_id,
        )
        if is_assigned:
            # Coach is verified on active roster
            return
        raise ForbiddenException(
            "Access denied: Coach does not have an active roster assignment for this athlete. "
            "Cross-team and unassigned athlete inspection is prohibited."
        )

    # 4. Recruiter consent-gated access
    if "recruiter" in user_roles:
        recruiter = db.scalars(
            select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)
        ).first()
        if not recruiter:
            raise ForbiddenException("Unauthorized: Recruiter profile not registered.")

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

        if not consent:
            raise ForbiddenException(
                "Consent required: This athlete has not granted approved scouting consent to your recruiter account."
            )

        grant_scope = getattr(consent, "scope", "basic")
        allowed_scopes = ("full", resource_scope)
        if grant_scope not in allowed_scopes:
            raise ForbiddenException(
                f"Consent scope '{grant_scope}' is insufficient to access {resource_scope} data."
            )
        return

    # 5. Default denial
    raise ForbiddenException("Unauthorized: You do not have permission to access this athlete's data.")
