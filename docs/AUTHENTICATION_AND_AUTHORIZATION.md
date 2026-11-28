# Authentication & Authorization Architecture
**Document:** `docs/AUTHENTICATION_AND_AUTHORIZATION.md`  
**Phase:** 1 — Backend Architecture & Infrastructure Foundation  
**Author:** Principal Software Architect & Security Engineer  
**Date:** 2026-11-23  

---

## 1. Authentication Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor Client as User / Browser
    participant API as FastAPI Gateway
    participant Auth as AuthService
    participant DB as PostgreSQL 18.1

    Note over Client, DB: Registration Flow
    Client->>API: POST /api/v1/auth/register (email, password, full_name, role)
    API->>Auth: register(request)
    Auth->>DB: Check email uniqueness
    Auth->>Auth: Hash password (Bcrypt)
    Auth->>DB: Create User + assign Role + create Profile placeholder
    Auth->>DB: Record AuditLog (USER_REGISTERED)
    Auth-->>Client: 201 Created (UserResponse without secrets)

    Note over Client, DB: Login Flow
    Client->>API: POST /api/v1/auth/login (email, password)
    API->>Auth: login(request)
    Auth->>DB: Fetch user by email
    Auth->>Auth: Verify password hash
    Auth->>Auth: Generate Access JWT (30 min) + Refresh JWT (7 days, unique JTI)
    Auth->>DB: Store SHA-256(refresh_token) in refresh_sessions
    Auth->>DB: Record AuditLog (USER_LOGIN_SUCCESS)
    Auth-->>Client: 200 OK (access_token, refresh_token, expires_in)

    Note over Client, DB: Token Refresh with Rotation
    Client->>API: POST /api/v1/auth/refresh (refresh_token)
    API->>Auth: refresh(request)
    Auth->>Auth: Decode & validate refresh JWT
    Auth->>DB: Query active session by SHA-256(refresh_token)
    Auth->>DB: Revoke old session (revoked_at = NOW())
    Auth->>Auth: Generate NEW Access + Refresh token pair
    Auth->>DB: Store NEW SHA-256(new_refresh_token)
    Auth-->>Client: 200 OK (new_access_token, new_refresh_token)
```

---

## 2. Cryptographic and Security Specifications

| Mechanism | Implementation Detail | Security Defense |
|:---|:---|:---|
| **Password Hashing** | Bcrypt with automatic salt generation via `passlib` | Defends against precomputed rainbow table attacks. |
| **Access Tokens** | Signed JWT (HS256) with 30-minute lifespan | Minimizes window of exposure if intercepted. |
| **Refresh Tokens** | Signed JWT with unique UUIDv4 `jti` and 7-day lifespan | Uniquely identifiable; prevents collision even within the same timestamp second. |
| **Token Session Storage** | Stored as `SHA-256(refresh_token)` | Mitigates database dump exposure; raw tokens never stored. |
| **Session Rotation** | Every refresh operation revokes the previous token | Detects token theft; attempts to reuse revoked tokens trigger 401. |
| **Anti-Enumeration** | Identical 401 message for bad email or bad password | Prevents user enumeration via login probing. |

---

## 3. Role-Based Access Control (RBAC) Architecture

Three foundational roles are established:
1. **`athlete`:**
   - Full read/write authority over own personal profile, biometrics, training logs, and consent permissions.
   - Zero access to other athletes' private records.
   - Authority to grant or revoke recruiter access requests.
2. **`recruiter`:**
   - Authority to browse public athlete benchmarks (sport, position, 40m dash, vertical jump).
   - **Zero default access to athlete medical history, injury history, or live telemetry.**
   - Authority to initiate talent recruitment inquiries and draft contract proposals.
3. **`admin`:**
   - Platform governance, verification of recruiter organizational credentials, and audit log inspection.

### Reusable Authorization Dependencies (`backend/app/core/dependencies.py`):
```python
# Authenticates Bearer JWT and returns active User entity
user = Depends(get_current_user)

# Generic multi-role guard
guard = Depends(require_roles("athlete", "admin"))

# Convenience domain guards
current_athlete = Depends(require_athlete)
current_recruiter = Depends(require_recruiter)
current_admin = Depends(require_admin)
```
