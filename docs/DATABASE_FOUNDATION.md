# Database Foundation & Modeling Specification
**Document:** `docs/DATABASE_FOUNDATION.md`  
**Phase:** 1 — Backend Architecture & Infrastructure Foundation  
**Author:** Principal Software Architect & Database Engineer  
**Date:** 2026-11-23  

---

## 1. Entity-Relationship Model

```mermaid
erDiagram
    users ||--o{ user_roles : "has assigned"
    roles ||--o{ user_roles : "is assigned to"
    users ||--o{ refresh_sessions : "maintains"
    users ||--o{ audit_logs : "initiates"
    users ||--o| athlete_profiles : "owns profile"
    users ||--o| recruiter_profiles : "owns profile"

    users {
        UUID id PK
        string email UK
        string password_hash
        string full_name
        boolean is_active
        boolean is_verified
        timestamp last_login_at
        timestamp created_at
        timestamp updated_at
    }

    roles {
        int id PK
        string name UK
        string description
        timestamp created_at
    }

    user_roles {
        int id PK
        UUID user_id FK
        int role_id FK
        timestamp assigned_at
    }

    refresh_sessions {
        UUID id PK
        UUID user_id FK
        string token_hash UK
        timestamp expires_at
        timestamp revoked_at
        timestamp created_at
    }

    audit_logs {
        UUID id PK
        UUID actor_user_id FK
        string action
        string resource_type
        string resource_id
        jsonb metadata
        string ip_address
        timestamp created_at
    }

    athlete_profiles {
        UUID id PK
        UUID user_id FK,UK
        string sport
        string position
        date date_of_birth
        string gender
        float height_cm
        float weight_kg
        string country
        string city
        string profile_image_url
        string bio
        int experience_years
        string verification_status
        timestamp created_at
        timestamp updated_at
    }

    recruiter_profiles {
        UUID id PK
        UUID user_id FK,UK
        string organization
        string designation
        string organization_type
        string verification_status
        jsonb profile_info
        timestamp created_at
        timestamp updated_at
    }
```

---

## 2. Table Specifications & Index Strategy

### Table: `users`
- `id` (UUID PK): Non-sequential identifier preventing ID enumeration.
- `email` (VARCHAR(255) UNIQUE): Indexed; case-insensitive comparison enforced in repository.
- `password_hash` (VARCHAR(255)): Bcrypt cryptographic digest with automatic work factor salt.
- Indexes: `ix_users_email` (Unique B-tree).

### Table: `roles` & `user_roles`
- Normalized Role-Based Access Control (RBAC).
- Pre-seeded canonical records: `athlete`, `recruiter`, `admin`.
- Composite Unique Constraint: `uq_user_roles_user_id_role_id` preventing duplicate role assignment.

### Table: `refresh_sessions`
- Secure token storage: Only the **SHA-256 hash** of the refresh token is stored (`token_hash`). If the database is compromised, attackers cannot reconstruct active refresh JWTs.
- `revoked_at` (TIMESTAMP NULL): Enables immediate revocation on logout or suspicious rotation.
- Indexes: `ix_refresh_sessions_token_hash` (Unique), `ix_refresh_sessions_expires_at`.

### Table: `audit_logs`
- Append-only compliance log recording critical authentication and profile events.
- `metadata` (JSONB): Captures arbitrary event contexts without rigid schema overhead.
- Indexes: `ix_audit_logs_action`, `ix_audit_logs_created_at`, `ix_audit_logs_actor_user_id`.

### Tables: `athlete_profiles` & `recruiter_profiles`
- Strict 1-to-1 relationships with `users` (`user_id` marked `UNIQUE` and `ondelete="CASCADE"`).
- `athlete_profiles`: Public athletic attributes indexed (`sport`, `position`, `country`, `verification_status`). Sensitive health telemetry is excluded from this table and reserved for Phase 2 consent-protected schemas.

---

## 3. Database Migration Engineering

- Schema versioning is managed strictly via **Alembic** (`backend/alembic.ini`).
- Dynamic connection resolution reads from `backend/app/core/config.py`.
- Initial applied migration: `0001_initial_foundation` creates all 7 foundational tables, sets up foreign keys, and seeds the 3 foundational roles within a single transactional DDL block.
- Applied and verified against:
  - `athlete_mgmt` (Development database)
  - `athlete_mgmt_test` (Automated testing database)
