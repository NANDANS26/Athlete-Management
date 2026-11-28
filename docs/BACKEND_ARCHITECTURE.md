# Backend Architecture Specification
**Document:** `docs/BACKEND_ARCHITECTURE.md`  
**Phase:** 1 — Backend Architecture & Infrastructure Foundation  
**Author:** Principal Software Architect & Backend Engineer  
**Date:** 2026-11-23  

---

## 1. Architectural Style: Modular Monolith

The backend foundation is implemented as a **Modular Monolith** using **Python 3.11** and **FastAPI**. It organizes domain capabilities (`auth`, `users`, `athletes`, `recruiters`, `health`, `training`, `analytics`, `ai`) into coherent internal modules with strict interface boundaries, avoiding the operational overhead, network latency, and distributed transaction complexity of microservices while maintaining high testability and clean domain isolation.

```mermaid
flowchart TD
    Client["Frontend Client<br/>(React / Web / Mobile)"]

    subgraph EntryPoint ["FastAPI Application Gateway"]
        Uvicorn["Uvicorn ASGI Server (:8000)"]
        Middleware["Correlation & Process Timing Middleware"]
        CORSMid["CORS Middleware"]
        Router["API Router (/api/v1)"]
    end

    subgraph CoreLayer ["Core Infrastructure"]
        Config["Pydantic Settings (config.py)"]
        Security["Crypto & JWT (security.py)"]
        Logging["Structured Logger (logging.py)"]
        Exceptions["Global Exception Handlers (exceptions.py)"]
        Dependencies["RBAC Guards (dependencies.py)"]
    end

    subgraph DomainModules ["Domain Modules"]
        AuthMod["Auth Module<br/>(schemas, service, repo)"]
        AthletesMod["Athletes Module"]
        RecruitersMod["Recruiters Module"]
        HealthMod["Health & Wearables Module"]
    end

    subgraph PersistenceLayer ["Persistence Layer"]
        DBSession["SQLAlchemy 2.0 Engine & Connection Pool"]
        PostgresDB[(PostgreSQL 18.1 DB)]
        AlembicRunner["Alembic Migrations"]
    end

    Client -->|HTTPS REST| Uvicorn --> Middleware --> CORSMid --> Router
    Router --> Dependencies --> AuthMod
    Router --> Dependencies --> AthletesMod
    Router --> Dependencies --> RecruitersMod
    
    AuthMod --> DBSession
    AthletesMod --> DBSession
    RecruitersMod --> DBSession
    DBSession <--> PostgresDB
    AlembicRunner -.->|Versioned DDL| PostgresDB
```

---

## 2. Layered Module Structure

Every domain module follows a clean 3-tier internal separation:
1. **Schemas (`schemas.py`):** Pydantic v2 models that strictly validate input payloads and serialize output contracts, never leaking SQLAlchemy models or database internal IDs directly.
2. **Service (`service.py`):** Pure domain business logic, coordinating token issuance, password hashing, validation rules, and audit logging.
3. **Repository (`repository.py`):** Encapsulates all SQLAlchemy queries, session flushes, and database writes.

---

## 3. Cross-Cutting Concerns

- **Request Correlation:** Every incoming request receives an `X-Correlation-ID` (extracted from caller or generated via UUIDv4) which travels through logging contexts and returns in the response header.
- **Latency Tracking:** The `X-Process-Time` header reports total execution duration in seconds.
- **Connection Pooling:** SQLAlchemy `QueuePool` maintains 10 persistent connections with 20 burst overflow connections, 30s timeout, and 30-minute recycle limits with `pool_pre_ping=True` to eliminate stale connections.
- **Error Handling:** Global exception handlers transform application exceptions into uniform JSON structures:
  ```json
  {
    "success": false,
    "error": {
      "code": "UNAUTHORIZED",
      "message": "Invalid email or password",
      "details": null
    },
    "correlation_id": "8fa1945a-6945-420a-8bf8-d3fa7167f2bc"
  }
  ```
