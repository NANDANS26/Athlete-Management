# PHASE 6 SECURITY AND RUNTIME AUDIT
## Comprehensive Native Host Security, Credential Protection & Sandboxing
### Athlete Management Platform

This document presents the security posture, host-level isolation, runtime protections, and credential management standards implemented for Phase 6.

---

## 1. Zero Docker & Attack Surface Reduction

By completely excluding Docker, container daemons, Docker sockets (`/var/run/docker.sock`), and container registries, the platform eliminates common container-related vulnerability classes:
- **No Docker Daemon Privilege Escalation:** Eliminates risks associated with root-equivalent Docker daemon access.
- **No Insecure Base Images:** No unpatched intermediate container base OS vulnerabilities; all packages are managed by the host OS package manager and verified virtual environments.
- **No Container Bridge Routing Bypass:** Native reverse proxying binds directly to loopback (`127.0.0.1`), ensuring unauthenticated backend endpoints cannot be accessed from outside the host.

---

## 2. Configuration Validation & Secret Hardening

Configuration parsing in `backend/app/core/config.py` uses Pydantic 2 with strict production validation:
- **`DEBUG=False` Enforcement:** Production startup is rejected with an exception if `DEBUG` is set to `True`.
- **Secret Key Length:** `SECRET_KEY` must be at least 32 characters in length.
- **Insecure Secret Rejection:** Hardcoded development keys (e.g. `change-this-in-production-use-a-real-secret-key-32-chars-min`) are explicitly blocked in production.
- **File Permissions:** Environment files (`.env`) are restricted to `chmod 600` (readable only by the service owner).

---

## 3. Telemetry Security & Automated Redaction

To prevent sensitive user information, credentials, and tokens from leaking into logs, logging formatters (`StructuredJsonFormatter`) enforce automated redaction:
- **Key-Based Redaction:** Automatically masks any field whose name matches regex:
  `r"(password|secret|token|jwt|auth|access_token|refresh_token|cookie|api_key|credential|ssn|private)"`
- **Query Parameter Redaction:** URL query strings containing tokens or authentication codes are cleansed (`token=[REDACTED]`).
- **Stack Trace Suppression:** Detailed exception stack traces are suppressed in production mode (`settings.DEBUG=False`) and only exception type and message are logged.

---

## 4. Protected Prometheus Metrics Access

To prevent internal operational details, system metrics, and endpoint cardinality from being leaked to public actors:
1. **Network Level Restriction:** Reverse proxy (Nginx) configuration restricts `location = /metrics` to internal scraping subnets (`127.0.0.1`, RFC 1918 private ranges) and denies public access.
2. **Application Level Access Control:** `verify_metrics_access` enforces:
   - Configurable IP whitelisting (`METRICS_ALLOWED_IPS`).
   - Token authentication (`METRICS_HTTP_AUTH_TOKEN`) via `Authorization: Bearer <TOKEN>` or `X-Metrics-Token: <TOKEN>`.
   - Feature flag disablement (`METRICS_ENABLED=False`) returns 404, masking the endpoint's existence.

---

## 5. Native OS Sandboxing & Process Privileges

### Linux Systemd Sandboxing
The production systemd unit file (`deploy/native/systemd/athlete-backend.service`) implements strong Linux kernel sandboxing:
- `User=athlete` / `Group=athlete`: Executes as an unprivileged dedicated service user (never root).
- `ProtectSystem=full`: Mounts `/usr`, `/boot`, and `/etc` read-only for the process.
- `ProtectHome=true`: Denies access to `/home`, `/root`, and user directories.
- `NoNewPrivileges=true`: Prevents execution of setuid/setgid binaries.
- `PrivateTmp=true`: Allocates an isolated, private `/tmp` namespace.

### Windows Service Security
- Services run under controlled service accounts or dedicated unprivileged user accounts with restricted file system ACLs.

---

## 6. Authentication & Session Protections Preserved

All Phase 3.5 security controls remain strictly active:
- **Argon2id Hashing:** High-memory, time-cost password hashing.
- **In-Memory Access Tokens:** Short-lived JWT access tokens stored solely in client memory.
- **HttpOnly Refresh Cookies:** Secure, SameSite=Lax refresh cookies with server-side token rotation.
- **Reuse Detection Alarm:** Any replay of an old refresh token immediately invalidates the entire token family and triggers a security alarm.
- **Athlete/Recruiter Consent Isolation:** Recruiter access to athlete health and metrics is gated by explicit athlete consent records. Cross-athlete IDOR access is verified and blocked with 403 Forbidden.
