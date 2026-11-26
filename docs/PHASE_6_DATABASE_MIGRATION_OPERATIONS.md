# PHASE 6 DATABASE MIGRATION OPERATIONS
## Operational Guide for Schema Evolution, Pre-Flight Verification & Out-of-Process Migrations
### Athlete Management Platform

This document outlines the database migration architecture, explains why automatic migrations inside web workers are dangerous, and provides standard operational procedures for executing schema updates safely on host infrastructure.

---

## 1. Architectural Mandate: No Auto-Migrations in Web Workers

### The Problem with Auto-Migrations
In multi-worker ASGI architectures (such as Uvicorn running with 4 or 8 workers), executing `alembic upgrade head` inside application startup lifecycle hooks (`lifespan` or `on_startup`) creates severe operational risks:
1. **Concurrent Table Locks:** Multiple worker processes start concurrently and attempt to acquire exclusive DDL locks on `alembic_version` and application tables simultaneously.
2. **Deadlocks and Boot Failures:** Race conditions frequently cause transactions to deadlock or abort, crashing one or more worker processes during boot.
3. **Partial Migrations:** If one worker crashes halfway through a migration step, subsequent workers may encounter schema state inconsistency.
4. **Deploy Downtime:** If a migration takes 10 seconds to execute, all ASGI worker processes block HTTP health checks until migrations finish, causing load balancers or systemd to flag the service as degraded.

### The Solution: Explicit Out-of-Process CLI Runner
Database migrations are strictly separated from web worker process lifecycles. Migrations must be executed as a dedicated, single-process, one-shot task before any ASGI worker processes are spawned.

---

## 2. CLI Migration Runner (`scripts/migrate.py` / `migrate.ps1`)

The migration runner is implemented in `backend/app/cli/migrate.py` with entry points at `scripts/migrate.py` and `scripts/migrate.ps1`.

### Core Capabilities
1. **Pre-Flight Database Check:** Runs `SELECT 1` against the target PostgreSQL host with a strict 5-second timeout. If the database is unreachable, it logs a clear diagnostic message and halts immediately with exit code 1.
2. **Schema Verification (`--check`):** Compares the current database revision from the `alembic_version` table against the highest head revision in migration scripts. Exits `0` if up to date, `1` if pending migrations exist.
3. **Dry-Run Mode (`--dry-run`):** Generates and prints the exact SQL DDL statements that would be applied without modifying the database.
4. **Targeted Upgrades & Rollbacks:** Supports applying specific revision targets or performing controlled rollbacks (`--downgrade <rev>`).

---

## 3. Operational Procedures

### 3.1. Checking Migration Status
```bash
# Python CLI
python scripts/migrate.py --check

# PowerShell CLI (Windows)
.\scripts\migrate.ps1 -Action check
```
Sample Output:
```
2026-11-26 18:54:02 [INFO] athlete_management.migrate: Pre-flight database connectivity check passed.
2026-11-26 18:54:02 [INFO] athlete_management.migrate: Current DB revision: bad8b13dfad9
2026-11-26 18:54:02 [INFO] athlete_management.migrate: Latest head revision: bad8b13dfad9
2026-11-26 18:54:02 [INFO] athlete_management.migrate: SUCCESS: Database schema is completely up to date.
```

### 3.2. Dry-Run SQL Inspection
Before applying migrations in production, review generated DDL:
```bash
python scripts/migrate.py --dry-run
```

### 3.3. Executing Production Migrations
```bash
# Apply all pending migrations to head
python scripts/migrate.py --upgrade

# Windows PowerShell equivalent
.\scripts\migrate.ps1 -Action upgrade
```

### 3.4. Schema Rollback
If a newly deployed migration must be reverted:
```bash
# Revert to a specific revision
python scripts/migrate.py --downgrade <TARGET_REVISION>

# Windows PowerShell
.\scripts\migrate.ps1 -Action downgrade -Revision <TARGET_REVISION>
```

---

## 4. Integration into Service Supervision

In native systemd deployments, the migration runner is executed as an `ExecStartPre` directive in the unit file:
```ini
[Service]
# Runs one-shot migration before worker execution
ExecStartPre=/opt/athlete-management/backend/.venv/bin/python /opt/athlete-management/scripts/migrate.py --upgrade

# Only starts Uvicorn workers after migration succeeds with code 0
ExecStart=/opt/athlete-management/backend/.venv/bin/python /opt/athlete-management/scripts/run_production_backend.py
```
If the migration fails or database pre-flight checks time out, `ExecStartPre` halts startup immediately, preventing faulty application code from running against an incompatible schema.
