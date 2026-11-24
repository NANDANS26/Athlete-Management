# Consent-Gated Access Control & Sports Data Privacy

## 1. Compliance Mandate

Athletic biological telemetry, physiological metrics (heart rate variability, resting heart rate, sleep architecture), medical history, and injury recovery logs constitute **sensitive category personal health data** under GDPR (Article 9) and international sports privacy regulations.

Recruiters, scouts, and talent evaluators **must never be granted unrestricted, unconsented access** to athlete medical, physiological, or private biometric records.

---

## 2. Consent Enforcement Workflow

```mermaid
sequenceDiagram
    autonumber
    actor Recruiter
    participant Frontend as React Frontend
    participant API as FastAPI Backend
    participant DB as PostgreSQL Database
    actor Athlete

    Recruiter->>Frontend: Browse Talent Directory
    Frontend->>API: GET /api/v1/scouting/athletes
    API->>DB: Query athlete_profiles
    Note over API: Apply privacy field masking:<br/>injuryStatus = 'RESTRICTED'<br/>recoveryScore = null<br/>contactEmail = null
    API-->>Frontend: Return masked athlete directory
    Frontend-->>Recruiter: Display public athletic benchmarks (speed, strength)

    Recruiter->>Frontend: Click "Request Full Access"
    Frontend->>API: POST /api/v1/scouting/consent/request
    API->>DB: INSERT into recruiter_consents (is_granted=FALSE, scope='full_metrics')
    API->>DB: INSERT into notifications (user_id=athlete_id, category='recruiter')
    API-->>Frontend: Request dispatched

    Athlete->>Frontend: View Notifications / Privacy Settings
    Frontend->>API: GET /api/v1/notifications
    Athlete->>Frontend: Click "Approve Consent Request"
    Frontend->>API: POST /api/v1/scouting/consent/{id}/grant
    API->>DB: UPDATE recruiter_consents SET is_granted=TRUE, expires_at=now() + 30 days
    API-->>Frontend: Consent granted confirmed

    Recruiter->>Frontend: Open Detailed Athlete Profile
    Frontend->>API: GET /api/v1/scouting/athletes/{athlete_id}
    API->>DB: Verify recruiter_consents (is_granted=TRUE, expires_at > now())
    Note over API: Consent verification PASSED.<br/>Unmask detailed physiological & injury telemetry.
    API-->>Frontend: Return authorized full athletic dossier
    Frontend-->>Recruiter: Display full performance, recovery, and injury telemetry
```

---

## 3. Data Masking Policy Matrix

| Athletic Attribute Category | Public Scouting Search (No Consent) | Active Consent Token Granted |
| :--- | :--- | :--- |
| **Name & Sport** | Visible (`fullName`, `sport`, `position`) | Visible |
| **Physical Measurements** | Height, Weight (approximate ranges) | Precise height, weight, body fat %, muscle mass % |
| **Performance Test Results** | Verified personal bests (sprint speed, strength tests) | Full testing history, combine rankings, historical progression curves |
| **Wearable & Biometric Telemetry** | **REDACTED / NULL** | Daily sleep duration, HRV, resting HR, fatigue levels |
| **Clinical Injury Logs** | **REDACTED / "RESTRICTED"** | Active diagnosis, return-to-play timeline, cleared physician status |
| **Direct Contact Info** | Masked (Must use platform inquiry endpoint) | Direct email, agent representation details |
| **Contract Status** | Availability status (e.g. "Available", "Under Contract") | Full contract terms (subject to direct contract authorization) |

---

## 4. Athlete Revocation Rights

Athletes possess unilateral authority to revoke any previously granted consent at any time:
- Revocation endpoint: `POST /api/v1/scouting/consent/{consent_id}/grant?grant=false`
- Upon revocation, `recruiter_consents.revoked_at` is stamped with `now()`, `is_granted` is set to `FALSE`, and subsequent recruiter queries immediately revert to masked output.
- All consent grants, approvals, and revocations are immutably recorded in `audit_logs`.
