# Authentication Migration Report

## 1. Migration Overview

The legacy application relied on Google Firebase Authentication for account creation, credential verification, and user sessions. This dependency has been completely eliminated and replaced with a modern, self-hosted **PostgreSQL 18.1 + FastAPI** authentication engine.

---

## 2. Key Architectural Differences

| Feature | Legacy Firebase Auth | New PostgreSQL + FastAPI Auth |
| :--- | :--- | :--- |
| **Credential Storage** | Google Cloud Cloud Identity Platform | `users` table in local PostgreSQL with Argon2id hashing |
| **Password Hashing** | Scrypt (proprietary Google salt) | Argon2id (`passlib` + `argon2-cffi`), memory cost 65536, time cost 3 |
| **Access Tokens** | Firebase ID Tokens (1-hour JWT) | HS256 JWT signed with server-side `JWT_SECRET_KEY` (15-min expiry) |
| **Refresh Tokens** | Managed opaquely by Google SDK | Rotated refresh tokens stored in `refresh_sessions` with SHA-256 digests |
| **Revocation** | Asynchronous / Complex | Instant server-side revocation on logout or reuse detection |
| **Role Enforcement** | Firebase Custom Claims (often out of sync) | Direct relational lookup in `user_roles` with SQL foreign keys |
| **Auditing** | Cloud Audit Logs (GCP console only) | Integrated relational `audit_logs` table tracking IP and action |

---

## 3. Security Hardening Measures

1. **Argon2id Password Security**:
   - Resists GPU and ASIC brute-force attacks through memory-hard hashing.
2. **Refresh Token Rotation**:
   - Every refresh request generates a new token pair and revokes the previous refresh session.
   - If an expired or already-revoked refresh token is submitted, the system flags token reuse, immediately revoking all active sessions for that user and logging a critical security event to `audit_logs`.
3. **Zero Secrets in Frontend**:
   - Eliminated all Firebase config objects, API keys, client secrets, and environment variables from Vite frontend bundles.
