# System Transformation Blueprint
**Document:** `docs/SYSTEM_TRANSFORMATION_BLUEPRINT.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. Target Architecture: The Sports Intelligence Platform

The modernized platform unifies sports operations, biometric telemetry, talent scouting, and custom machine learning within a high-performance **modular monolith** backend built on FastAPI and PostgreSQL, serving the existing React + Vite frontend.

```mermaid
graph TD
    Client["React + TypeScript + Vite Frontend<br/>(Tailwind CSS, Framer Motion, Recharts)"]
    
    subgraph BackendGateway ["FastAPI Application Gateway (:8000)"]
        Router["API Router (/api/v1)"]
        CORS["CORS & Request Correlation Middleware"]
        AuthMiddleware["JWT Authentication & RBAC Dependencies"]
        GlobalExceptions["Global Exception Handler & Structured Logging"]
    end

    subgraph CoreModules ["FastAPI Domain Modules"]
        AuthMod["Auth & Sessions Module"]
        AthletesMod["Athletes Profile & Consent Module"]
        RecruitersMod["Recruiters & Scouting Module"]
        HealthMod["Health Telemetry & Wearables Module"]
        TrainingMod["Training Plans & Workload Module"]
        AnalyticsMod["Sports Analytics & Comparison Module"]
        AIMod["ML Prediction & Injury Screening Module"]
    end

    subgraph DataStorage ["Data & Analytics Layer"]
        PostgresDB[(Local PostgreSQL 18.1<br/>Relational & JSONB Data)]
        Alembic["Alembic Schema Migrations"]
    end

    subgraph ExternalIntegrations ["Secured Backend Integrations"]
        GoogleFitExt["Google Fit API (Backend OAuth)"]
        StravaExt["Strava API"]
        LLMProvider["LLM / Custom Model Serving"]
    end

    Client -->|HTTPS JSON REST| Router
    Router --> CORS --> AuthMiddleware --> GlobalExceptions
    
    AuthMiddleware --> AuthMod
    AuthMiddleware --> AthletesMod
    AuthMiddleware --> RecruitersMod
    AuthMiddleware --> HealthMod
    AuthMiddleware --> TrainingMod
    AuthMiddleware --> AnalyticsMod
    AuthMiddleware --> AIMod

    CoreModules --> PostgresDB
    Alembic -.->|Applies Migrations| PostgresDB
    
    HealthMod --> GoogleFitExt
    HealthMod --> StravaExt
    AIMod --> LLMProvider
```

---

## 2. Domain Module Boundaries & Responsibilities

1. **`auth`:** User registration, password hashing (Argon2 / Bcrypt), access and refresh tokens, refresh session revocation, and current user profile retrieval.
2. **`athletes`:** Athlete biological profiles, positions, biometrics, training goals, and privacy settings.
3. **`recruiters`:** Organization verification, recruiter profiles, candidate bookmarking, and scouting inquiries.
4. **`scouting`:** Role-guarded athlete discovery with consent-based data masking.
5. **`health`:** Ingestion and time-series aggregation of heart rate, sleep, calories, steps, and recovery metrics.
6. **`training`:** Weekly training schedules, workout tracking, volume calculations, and exercise libraries.
7. **`analytics`:** Multi-athlete benchmark comparisons, percentile rankings, and historical progress trajectories.
8. **`ai`:** Custom machine learning inference for injury-risk screening, workload anomaly detection, and scouting recommendations.

---

## 3. Strict Security & Consent Principles

1. **Principle of Least Privilege:**
   Recruiters never have default access to raw telemetry or medical conditions. Public recruiter queries only access sanitized physical test benchmarks (e.g. 40m sprint, vertical jump, game statistics).
2. **Explicit Consent Tokens:**
   Access to medical, injury, or raw biometric data requires a cryptographically verified `athlete_recruiter_access` record initiated by the recruiter and approved by the athlete.
3. **Auditing of All Access:**
   Every recruiter view of an athlete record is logged in `audit_logs` with actor ID, timestamp, and accessed resource.
4. **Zero Frontend Secrets:**
   All third-party credentials (OAuth secrets, AI API keys) reside exclusively in backend environment configuration files.
