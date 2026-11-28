# Migration Strategy & Phased Evolution Plan
**Document:** `docs/MIGRATION_STRATEGY.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. Migration Philosophy: The Strangler Fig Pattern

To modernize the Athlete Management platform without disrupting existing functionality or alienating users, the platform employs the **Strangler Fig Pattern**.

```
Principles of the Transformation:
1. Preserve Frontend Visuals: The existing React + Tailwind UI components remain the visual interface.
2. Zero Premature Deletion: Firebase Auth, Firestore, and client Gemini remain operational until replaced by verified backend endpoints.
3. Modular Monolith Backend: A unified FastAPI backend manages domain boundaries (auth, athletes, recruiters, health, ai) in a clean single codebase.
4. Reproducible Migrations: All database schema evolutions are versioned via Alembic migrations.
5. Strict RBAC Enforcement: Recruiters never access athlete medical telemetry without cryptographically verifiable consent tokens.
```

---

## 2. Multi-Phase Roadmap

```mermaid
flowchart LR
    P0["Phase 0<br/>Repo Intelligence<br/>& Technical Audit"] --> P1["Phase 1<br/>FastAPI Backend &<br/>PostgreSQL Foundation"]
    P1 --> P2["Phase 2<br/>PostgreSQL Data Architecture<br/>& Complete Data Migration"]
    P2 --> P3["Phase 3<br/>Frontend API Adapter Layer<br/>& Firebase Decommission"]
    P3 --> P4["Phase 4<br/>Custom ML Pipeline<br/>& Sports Intelligence Models"]
    P4 --> P5["Phase 5<br/>Production Hardening,<br/>CI/CD & Deployment"]
```

### Phase 0: Repository Intelligence & Complete Audit (Current)
- Complete recursive file tree inspection.
- Discovery of all 36 components, 17 routes, legacy services, and mock dependencies.
- Security vulnerability detection (exposed secrets, unrestricted recruiter reads).
- Baseline build and lint report.
- Deliverables: 10 baseline audit documents in `docs/`.

### Phase 1: Backend Architecture & Infrastructure Foundation (Current)
- Initialize Python 3.11 FastAPI backend (`backend/app`).
- Centralized configuration via Pydantic Settings (`backend/app/core/config.py`).
- PostgreSQL SQLAlchemy 2.x session engine and connection pooling.
- Foundational domain models: `User`, `Role`, `UserRole`, `RefreshSession`, `AuditLog`, `AthleteProfile`, `RecruiterProfile`.
- Alembic database migration pipeline.
- Secure authentication: Argon2/Bcrypt password hashing, JWT signing, refresh token rotation.
- Core endpoints: Health, Readiness, Auth Register, Login, Refresh, Logout, Me.
- Unit and integration testing suite with `pytest` and `httpx`.

### Phase 2: Complete Relational Schema & Data Migration (Next Assignment)
- Design full relational schemas: physical tests, wearable telemetry, nutrition meals, training workouts, contract negotiations, recruiter-athlete consent grants.
- Seed data migration script to import existing mock profiles into PostgreSQL without data corruption.

### Phase 3: Frontend API Adaptation & BaaS Sunset
- Introduce typed frontend API client (`src/api/client.ts`).
- Progressively rewire registration and login components to the FastAPI endpoints.
- Transition wearable sync from client OAuth secrets to backend OAuth exchange.
- Safely remove `@google/generative-ai` and `firebase` from frontend dependencies once all flows are backed by FastAPI.

### Phase 4: Machine Learning & Sports Intelligence Models
- Replace prompt-based Gemini fallbacks with specialized Python ML models (scikit-learn, PyTorch/ONNX):
  - Athlete performance anomaly detection.
  - Workload and injury-risk predictive screening.
  - Position-specific talent similarity matching.
  - Explainable feature attributions for recruiter scouting.

### Phase 5: Production Deployment & Observability
- Docker containerization for backend and frontend.
- Structured telemetry, Prometheus metrics, and automated migration runner.
