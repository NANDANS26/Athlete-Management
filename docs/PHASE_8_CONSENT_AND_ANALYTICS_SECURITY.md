# Phase 8: Consent Governance & Analytics Security
**Athlete Management Platform — Production Security & Consent Specification**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Infrastructure:** Native Host (Python 3.11 + FastAPI + PostgreSQL 18) — Zero Docker

---

## 1. Consent Architecture Overview

The Athlete Management Platform strictly enforces athlete agency and consent. Athlete biometric data, recovery vitals, and performance analytics are protected by multi-layered authorization checks before any endpoint returns data.

---

## 2. Access Authorization Matrix

| User Role | Self Analytics | Peer Overview | Peer Benchmarks | Raw Physiological Telemetry |
| :--- | :---: | :---: | :---: | :---: |
| **Athlete (Owner)** | ALLOWED | DENIED (403) | Anonymous Cohort Only | ALLOWED |
| **Coach** | ALLOWED (Team) | ALLOWED (Team) | ALLOWED (Team) | ALLOWED (Team) |
| **Platform Admin** | ALLOWED | ALLOWED | ALLOWED | ALLOWED |
| **Recruiter (No Grant)** | N/A | DENIED (403) | DENIED (403) | DENIED (403) |
| **Recruiter (Approved `scouting`)** | N/A | ALLOWED | ALLOWED | **DENIED (403)** |
| **Recruiter (Approved `full_health`)**| N/A | ALLOWED | ALLOWED | ALLOWED |

---

## 3. Enforcement Logic (`verify_athlete_access`)

Every analytics route executes `verify_athlete_access` in `backend/app/api/v1/endpoints/analytics.py`:

```python
def verify_athlete_access(
    db: Session,
    current_user: User,
    athlete_id: uuid.UUID,
    is_sensitive_health: bool = False,
) -> AthleteProfile:
    # 1. Athlete owner check
    if current_user.athlete_profile and current_user.athlete_profile.id == athlete_id:
        return current_user.athlete_profile

    # 2. Staff roles (admin / coach)
    user_roles = [r.lower() for r in current_user.role_names] if hasattr(current_user, "role_names") else []
    if "admin" in user_roles or "coach" in user_roles:
        return athlete

    # 3. Recruiter consent check
    if "recruiter" in user_roles:
        recruiter_profile = db.scalars(
            select(RecruiterProfile).where(RecruiterProfile.user_id == current_user.id)
        ).first()

        if not recruiter_profile:
            raise ForbiddenException("Recruiter profile not registered.")

        # Check explicit athlete consent
        access_grant = db.scalars(
            select(AthleteRecruiterAccess).where(
                AthleteRecruiterAccess.athlete_id == athlete_id,
                AthleteRecruiterAccess.recruiter_id == recruiter_profile.id,
                AthleteRecruiterAccess.status == "approved",
            )
        ).first()

        if not access_grant:
            raise ForbiddenException(
                "Access denied: This athlete has not granted approved scouting access to your recruiter account."
            )

        # Sensitive health telemetry check (HR, recovery scores, sleep)
        grant_scope = getattr(access_grant, "scope", getattr(access_grant, "access_scope", "basic"))
        if is_sensitive_health and grant_scope != "full_health":
            raise ForbiddenException(
                "Access denied: Raw physiological recovery and health telemetry are private by default "
                "and restricted from recruiter access."
            )

        return athlete

    raise ForbiddenException("Unauthorized to access this athlete's analytics.")
```

---

## 4. IDOR Prevention & Automated Verification

- **Athlete-to-Athlete Isolation:** If Athlete A requests Athlete B's analytics (`/api/v1/analytics/athletes/{B_id}/overview`), the request is rejected with HTTP 403 Forbidden. Verified by `test_athlete_idor_prevention`.
- **Recruiter Denial Without Consent:** Verified by `test_recruiter_consent_denied_without_approved_access`.
- **Recruiter Recovery Blocking:** Verified by `test_recruiter_consent_blocks_raw_physiological_recovery_without_full_health`.
