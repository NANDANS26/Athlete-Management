# Athlete Management Platform — Backend Foundation

High-performance, modular monolith backend built with **Python 3.11**, **FastAPI**, **SQLAlchemy 2.x**, and **PostgreSQL 18.1**.

> **Note on Infrastructure**: Docker is explicitly NOT used. The platform runs natively against a locally installed PostgreSQL 18.1 server on Windows / standard host environments.

---

## Architecture Overview

```
backend/
├── app/
│   ├── main.py                     # FastAPI application factory & lifespan
│   ├── core/                       # Cross-cutting concerns
│   │   ├── config.py               # Pydantic Settings & environment variables
│   │   ├── security.py             # Argon2id password hashing & PyJWT token handling
│   │   ├── logging.py              # Structured logging & correlation filter
│   │   ├── exceptions.py           # Domain exception classes & HTTP handlers
│   │   ├── middleware.py           # Correlation ID & process timing headers
│   │   └── dependencies.py         # Auth validation & RBAC guards
│   ├── api/
│   │   ├── router.py               # Central v1 route aggregator (/api/v1)
│   │   └── v1/
│   │       └── endpoints/
│   │           ├── health.py       # Liveness and database readiness probes
│   │           ├── auth.py         # Registration, login, refresh, logout, me
│   │           ├── sports.py       # Sports taxonomy, positions, exercise library
│   │           ├── performance.py  # Performance test logging, PB summaries, timeline
│   │           ├── training.py     # Training plans, scheduled workouts, Foster load
│   │           ├── nutrition.py    # Meal logging, daily macros, hydration tracking
│   │           ├── athlete_health.py # Telemetry, recovery scores, wearable devices
│   │           ├── scouting.py     # Talent search, consent requests, recruiter shortlists
│   │           ├── contracts.py    # Contract lifecycle (draft -> signed), timeline events
│   │           ├── notifications.py# In-app alerts, preferences, community discussions
│   │           └── ai.py           # Server-side ML predictions & explainable AI recommendations
│   ├── database/
│   │   ├── base.py                 # DeclarativeBase & TimestampMixin
│   │   ├── session.py              # Engine, connection pooling, & get_db
│   │   └── models/                 # 48 SQLAlchemy 2.0 mapped relational models
│   │       ├── user.py             # User, Role, UserRole, Session, AuditLog, Preferences
│   │       ├── athlete.py          # AthleteProfile, RecruiterProfile, Achievements
│   │       ├── sports.py           # Sport, Position, TestDefinition, ExerciseLibrary
│   │       ├── performance.py      # PerformanceRecord, Target, BodyComp, Combine
│   │       ├── training.py         # TrainingPlan, TrainingSession, WorkoutExercise, SessionCompletion
│   │       ├── nutrition.py        # Meal, NutritionPlan, HydrationLog, DailySummary
│   │       ├── health.py           # PhysiologicalMetric, RecoveryRecord, WearableDevice, Injury
│   │       ├── scouting.py         # RecruiterShortlist, ShortlistItem, RecruiterConsent, Inquiries
│   │       ├── contracts.py        # AthleteContract, ContractEvent
│   │       ├── community.py        # Notification, CommunityPost, Comment, Vote
│   │       └── ai.py               # MLModel, ModelVersion, MLPrediction, MLRecommendation
│   └── alembic/                    # Version-controlled migration scripts
├── tests/                          # 29 automated tests (unit, integration, domain API)
├── alembic.ini                     # Alembic migration configuration
├── requirements.txt                # Pinned dependencies
└── .env.example                    # Environment template
```

---

## Local Development Quickstart (No Docker)

### 1. Prerequisites
- **PostgreSQL 18.1** installed locally on port 5432.
- Databases created: `athlete_mgmt` (development) and `athlete_mgmt_test` (testing).
- **Python 3.11+** installed.

### 2. Activate Virtual Environment
```powershell
# Windows
.\backend\.venv\Scripts\Activate.ps1

# Unix / macOS
source backend/.venv/bin/activate
```

### 3. Configure Environment Variables
```powershell
Copy-Item backend/.env.example backend/.env
```
Ensure `DATABASE_URL` matches your local PostgreSQL credentials:
```env
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/athlete_mgmt
TEST_DATABASE_URL=postgresql://postgres:postgres@localhost:5432/athlete_mgmt_test
```

### 4. Apply Database Migrations
```powershell
alembic -c backend/alembic.ini upgrade head
```

### 5. Start Development Server
```powershell
uvicorn backend.app.main:app --reload --port 8000
```
- Interactive OpenAPI Docs: `http://localhost:8000/docs`
- ReDoc Docs: `http://localhost:8000/redoc`
- Liveness Probe: `http://localhost:8000/api/v1/health`
- Readiness Probe: `http://localhost:8000/api/v1/health/ready`

---

## Running Automated Tests
```powershell
pytest backend/tests -v
```
All **29 automated tests** run against `athlete_mgmt_test` with transactional rollbacks, ensuring zero state contamination.
