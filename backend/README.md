# Athlete Management Platform — Backend Foundation

High-performance, modular monolith backend built with **Python 3.11**, **FastAPI**, **SQLAlchemy 2.x**, and **PostgreSQL**.

---

## Architecture Overview

```
backend/
├── app/
│   ├── main.py                     # FastAPI application factory & lifespan
│   ├── core/                       # Cross-cutting concerns
│   │   ├── config.py               # Pydantic Settings & environment variables
│   │   ├── security.py             # Bcrypt hashing & PyJWT token handling
│   │   ├── logging.py              # Structured logging & correlation filter
│   │   ├── exceptions.py           # Domain exception classes & HTTP handlers
│   │   ├── middleware.py           # Correlation ID & process timing headers
│   │   └── dependencies.py         # Auth validation & RBAC guards
│   ├── api/
│   │   ├── router.py               # Central v1 route aggregator
│   │   └── v1/
│   │       └── endpoints/
│   │           ├── health.py       # Liveness and database readiness probes
│   │           └── auth.py         # Registration, login, refresh, logout, me
│   ├── database/
│   │   ├── base.py                 # DeclarativeBase & TimestampMixin
│   │   ├── session.py              # Engine, connection pooling, & get_db
│   │   ├── models/                 # SQLAlchemy 2.0 mapped entities
│   │   │   ├── user.py             # User account model
│   │   │   ├── role.py             # Role & UserRole RBAC models
│   │   │   ├── session.py          # Hashed refresh token sessions
│   │   │   ├── audit.py            # Security audit logs
│   │   │   ├── athlete.py          # Athlete biological profile
│   │   │   └── recruiter.py        # Recruiter organization profile
│   │   └── migrations/             # Alembic migration environment
│   └── modules/                    # Business domain logic
│       └── auth/                   # Pydantic schemas, service, repository
├── tests/                          # 22 automated tests (unit, integration, API)
├── alembic.ini                     # Alembic configuration
├── requirements.txt                # Pinned dependencies
├── .env.example                    # Environment template
└── Dockerfile                      # Production container recipe
```

---

## Quickstart

### 1. Activate Environment
```bash
# Windows
.\backend\.venv\Scripts\activate

# Unix / macOS
source backend/.venv/bin/activate
```

### 2. Configure Environment
```bash
cp backend/.env.example backend/.env
```

### 3. Apply Alembic Migrations
```bash
alembic -c backend/alembic.ini upgrade head
```

### 4. Start Development Server
```bash
uvicorn backend.app.main:app --reload --port 8000
```
- Interactive OpenAPI Docs: `http://localhost:8000/docs`
- ReDoc Docs: `http://localhost:8000/redoc`
- Liveness Probe: `http://localhost:8000/api/v1/health`
- Readiness Probe: `http://localhost:8000/api/v1/health/ready`

---

## Running Automated Tests
```bash
pytest backend/tests -v
```
