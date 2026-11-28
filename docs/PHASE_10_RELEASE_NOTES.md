# RELEASE NOTES — ATHLETE MANAGEMENT PLATFORM v1.0.0-RC1
**Release Candidate:** `v1.0.0-RC1`
**Repository Branch:** `feature/platform-transformation`
**Baseline Checkpoint:** `994e994` (Phase 9)
**Final Release Commit Target:** `release: complete phase 10 final release engineering`
**Architecture:** Host-Native Execution (Strictly Docker-Free)

---

## 1. Release Overview

The Athlete Management Platform has reached its final production-ready milestone (`v1.0.0-RC1`). This release consolidates the end-to-end transformation of the platform from legacy mock architecture into an enterprise-grade, data-driven athlete performance and scouting intelligence system.

Every layer of the stack—from PostgreSQL 18 schema management, JWT/cookie authentication, role-based access control, machine learning forecasting with split conformal prediction, wearable telemetry ingestion, and longitudinal sports analytics—has been audited, security-hardened, and regression-verified.

---

## 2. Key Features & Subsystem Deliverables

### 2.1 Native Host Architecture & Zero-Docker Runtime
- Native execution on Python 3.11, PostgreSQL 18, and React 18 / Vite 5.1.
- Zero container overhead, no Dockerfile, no Compose, no Kubernetes.
- Native service definitions for Linux (`systemd`) and Windows (`NSSM` / PowerShell).
- Native Prometheus `/metrics` scraper exposition format with token and IP authorization.

### 2.2 Security & Fine-Grained Authorization
- **Coach Roster Authorization:** Enforces active organization membership matching between coach and athlete. Unassigned and cross-team inspections are strictly blocked with 403 Forbidden.
- **Rule 7 Medical Telemetry Protection:** Private physiological health and recovery data is isolated from recruiters, scouts, and unauthorized coaches.
- **Raw Wearable Payload Scrubbing:** Automated redaction of sensitive tokens, secrets, credentials, and emails from rejected vendor payloads.
- **Automated Data Minimization:** 30-day retention pruning of expired rejected telemetry records.
- **Session Protection:** Bcrypt work factor 12, short-lived JWT access tokens in memory, HttpOnly SameSite=Lax rotating refresh cookies, token family reuse detection, and double-submit CSRF defense.
- **Administrative Auditing:** Mandatory immutable logging in `audit_logs` for all privileged administrative access.

### 2.3 Longitudinal Sports Analytics & Machine Learning Core
- **Acute:Chronic Workload Ratio (ACWR):** 7-day acute to 28-day chronic workload ratio with clinical hazard zone alerts.
- **Empirical Percentile Engine:** Accurate ranking against distinct peer athletes ($N \ge 10$), personal-best trial selection, and small-cohort bias suppression.
- **Protected Phase 5 ML Core:** Champion SprintTrajectoryForecaster (`champion_model_v2.joblib`, SHA-256 `abb05b8d...`) delivering 90% coverage split conformal prediction intervals without target leakage or synthetic data mixing.

### 2.4 Wearable Integrations & Bridges
- Cloud OAuth2 and HMAC webhook receiver for Strava.
- Mobile companion bridge ingestion for Google Health Connect and Apple HealthKit.
- Web Bluetooth LE browser streaming for real-time heart rate monitors.

---

## 3. Configuration & Migration Notes

- **Alembic Database Head:** `e7f8a91b2c3d` (53 public tables).
- **Environment Template:** Use `.env.production.example` as the authoritative template for production deployments.
- **Secret Placeholders:** All production secrets (`SECRET_KEY`, `DATABASE_URL`, `METRICS_HTTP_AUTH_TOKEN`) must be replaced with strong, cryptographically generated values prior to production startup. Production startup automatically validates that `DEBUG=False` and that secrets meet minimum length and randomness requirements.

---

## 4. Documented Operational Limitations

1. **Empirical Percentiles ($N < 10$ Suppression):** For newly tracked sports or test protocols with fewer than 10 distinct peer athlete observations, percentiles are suppressed with an educational notice to prevent statistical distortion.
2. **Wearable Cloud Production Accounts:** Live syncing with Strava, Apple HealthKit, and Google Health Connect requires registering production API credentials with the respective vendor developer consoles.
3. **Bluetooth LE Browser Support:** Direct BLE streaming requires Chromium-based desktop browsers (Chrome, Edge) supporting the Web Bluetooth API.
