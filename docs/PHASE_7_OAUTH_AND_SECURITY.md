# Phase 7: OAuth Security, Token Cryptography & Privacy Boundaries
**Athlete Management Platform — Production Security Architecture**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Infrastructure:** Native Host (Python 3.11 + FastAPI + PostgreSQL 18) — Zero Docker

---

## 1. Threat Model & Security Objectives

Wearable devices track extremely sensitive physiological, biometric, and geospatial data. Unprotected storage of OAuth access tokens or unrestricted recruiter access to continuous telemetry presents severe privacy and security risks. Phase 7 implements a defense-in-depth model with four pillars:
1. **Authenticated Encryption at Rest for All Third-Party Tokens**.
2. **Cryptographic State Validation for CSRF & Replay Prevention**.
3. **Anti-IDOR Athlete Ownership Binding**.
4. **Strict Recruiter Privacy Boundaries & Isolation of Raw Biometrics**.

---

## 2. Token Encryption at Rest (Fernet Specification)

All third-party OAuth access and refresh tokens are encrypted at rest using **Fernet (AES-128-CBC + HMAC-SHA256)** prior to insertion into the `wearable_connections` table. Plaintext tokens never touch PostgreSQL storage.

### 2.1 Cryptographic Implementation (`backend/app/integrations/crypto.py`)
- **Key Source:** `settings.INTEGRATION_TOKEN_ENCRYPTION_KEY`.
- **Key Derivation Fallback:** If an explicit 32-byte URL-safe base64 key is not provided, the key is deterministically derived from `settings.SECRET_KEY` using SHA-256 and base64 URL-encoding.
- **Roundtrip Guarantees:**
  - `encrypt_token(raw: str) -> str`: Produces a timestamped, authenticated ciphertext string.
  - `decrypt_token(cipher: str) -> str`: Validates the HMAC signature and decrypts the plaintext. Invalid or tampered ciphertexts raise a decryption error; `None` returns `None`.

---

## 3. OAuth State Lifecycle & CSRF Mitigation

To prevent Cross-Site Request Forgery (CSRF) and OAuth login injection attacks, authorization states are stored in the `oauth_states` table:

```
[ Athlete Frontend ]
       |
       | 1. POST /api/v1/integrations/{provider}/connect
       v
[ FastAPI Backend ]
       |
       | 2. Generate secrets.token_urlsafe(32)
       | 3. Insert into oauth_states (expires_at = now + 10m, used = False, athlete_id = athlete.id)
       v
[ Redirect to Provider Authorization URL with state ]
       |
       | 4. Athlete logs in & authorizes on Provider (Strava / Google)
       v
[ Provider Redirects to Callback with code & state ]
       |
       | 5. GET /api/v1/integrations/{provider}/callback?code=...&state=...
       v
[ State Validation Engine ]
       |-- A. Does state exist in oauth_states? (No -> 403 Forbidden)
       |-- B. Has state expired (now > expires_at)? (Yes -> 403 Forbidden)
       |-- C. Has state already been consumed (used == True)? (Yes -> 403 Forbidden)
       |-- D. Does state.athlete_id match current_user.athlete_id? (No -> 403 IDOR Block)
       v
[ Mark state.used = True & Exchange Code for Tokens ]
```

### Key Security Attributes:
- **Lifetime:** Exactly 10 minutes.
- **Consumption:** Single-use only. Marked `used = True` immediately upon validation.
- **IDOR Protection:** Cross-athlete authorization theft is prevented by enforcing `state.athlete_id == current_athlete.id`.

---

## 4. Webhook Security & Verification Handshake

For asynchronous push updates (e.g., Strava Webhooks):
- **Verification Subscription Handshake:** Responds to HTTP GET `/strava/webhook` by validating `hub.verify_token == settings.STRAVA_WEBHOOK_VERIFY_TOKEN`. If matched, echoes `{"hub.challenge": challenge}`. Mismatched tokens immediately return HTTP 403 Forbidden.
- **Event Validation:** Incoming POST webhooks are sanitized, validated against connected athlete accounts, and dispatched to background workers without exposing sensitive internal IDs.

---

## 5. Recruiter Consent Boundaries & Physiological Isolation

Under Rule 7 of the Athlete Management architecture:
- **Raw Physiological Telemetry Is Never Public:** Continuous heart rate, sleeping patterns, stress measurements, and individual GPS breadcrumbs are private by default.
- **Recruiter Role Restrictions:** Recruiters requesting `/api/v1/analytics/athletes/{id}/recovery` or raw telemetry are rejected with HTTP 403 Forbidden unless an approved `AthleteRecruiterAccess` grant with explicit `full_health` scope exists.
- **Scouting Scope Limitation:** Recruiters with standard `scouting` scope can view aggregated performance records, event personal bests, and validated ACWR risk bands, but cannot inspect continuous physiological time-series data.
