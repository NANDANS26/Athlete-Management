# Phase 3.5 — Authorization, IDOR & Athlete Consent Audit

**Audit Date:** November 24, 2026  
**Security Status:** HARDENED & VERIFIED  

---

## 1. Compliance with Rule 7 (Athlete Data Protection)

**Rule 7 Mandate:** *Never allow recruiters unrestricted access to athlete health data.*

In this audit, we reviewed every endpoint capable of exposing biometric, physical test, medical, or workout information to non-owning users.

### Consent Matrix & Enforced Scopes
Consent is tracked in table `athlete_recruiter_access` with columns `scope`, `status`, `expires_at`, and `granted_at`:
- `full`: Unrestricted view of athlete performance, training, and consented health records.
- `performance`: View access restricted strictly to verified physical benchmarks and test history.
- `medical`: View access to past injuries and recovery metrics.
- `basic`: General athlete directory bio and sport position only.

---

## 2. Repaired Insecure Direct Object Reference (IDOR) Points

### 1. Performance Records (`/api/v1/performance/records`)
- **Before:** A caller could append `?athlete_id=<uuid>` to list another athlete's test records, or request `/performance/records/<id>` directly without verifying profile ownership.
- **After:** Implemented `check_athlete_access(athlete_id, current_user, db)`. If the caller is not the profile owner, it validates that:
  1. The user has an active recruiter profile.
  2. An approved consent record exists in `athlete_recruiter_access`.
  3. The consent record has not expired (`expires_at > now()`).
  4. The scope includes `'full'` or `'performance'`.
  5. Failure raises `HTTP 403 Forbidden`.

### 2. Training Plans & Sessions (`/api/v1/training/plans`)
- **Before:** `list_training_plans` allowed querying arbitrary `athlete_id`.
- **After:** Implemented `check_training_access()`. Only the owner or recruiters with valid active consent (`full` or `training`) can view training plans and days. Modifying sessions requires direct athlete profile ownership.

### 3. Recruiter Shortlists (`/api/v1/scouting/shortlists`)
- **Before:** Detail (`GET /scouting/shortlists/{id}`) and modification endpoints (`POST /scouting/shortlists/{id}/athletes`, `DELETE ...`) did not verify recruiter ownership.
- **After:** Endpoints verify `shortlist.recruiter_id == recruiter.id`, blocking unauthorized access with `HTTP 403 Forbidden`.

### 4. Wearable Device Connections (`/api/v1/wearables/connections`)
- **Before:** `/sync` endpoint did not verify connection ownership.
- **After:** Validates `conn.athlete_id == profile.id`, blocking cross-athlete sync tampering with `HTTP 403 Forbidden`.

---

## 3. Automated Test Verification

All IDOR barriers and consent transitions were verified with dedicated automated tests in `backend/tests/api/test_security_audit.py`:
- `test_performance_records_cross_athlete_idor_forbidden`: Passed.
- `test_recruiter_consent_access_lifecycle`: Passed.
- `test_shortlist_cross_recruiter_idor_forbidden`: Passed.
- `test_wearable_sync_cross_athlete_idor_and_honesty`: Passed.
