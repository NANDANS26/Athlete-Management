# Database Migration Report & Alembic Version Control

## 1. Migration History

The database schema evolution is managed via **Alembic**, maintaining an immutable audit trail of version-controlled revisions stored in `backend/alembic/versions/`.

| Revision ID | Message | Date Applied | Target Environment |
| :--- | :--- | :--- | :--- |
| `001_initial_schema` | Initial foundation schema (users, roles, profiles, refresh_sessions, audit_logs) | 2026-11-23 | `athlete_mgmt`, `athlete_mgmt_test` |
| `002_domain_schema` | Expanded comprehensive domain architecture (48 tables, sports taxonomy, performance, training, nutrition, health, scouting, contracts, community, ML) | 2026-11-24 | `athlete_mgmt`, `athlete_mgmt_test` |

---

## 2. Alembic Configuration

The migration engine is configured via:
- `backend/alembic.ini`: Standard entrypoint configured with `script_location = backend/alembic`.
- `backend/alembic/env.py`: Connects directly to the SQLAlchemy engine configured in `backend/app/core/config.py` using `DATABASE_URL`.
- `target_metadata = Base.metadata`: Dynamically imports all models from `backend/app/database/models/` ensuring complete autogenerate detection and foreign key alignment.

---

## 3. Migration Execution Commands

All migrations run against the local PostgreSQL 18.1 instance:

```powershell
# Activate local Python environment
.\backend\.venv\Scripts\Activate.ps1

# Upgrade target database to latest head
alembic -c backend/alembic.ini upgrade head

# Rollback one revision (if required for testing)
alembic -c backend/alembic.ini downgrade -1

# Show current database revision
alembic -c backend/alembic.ini current

# Generate a new autodetected migration
alembic -c backend/alembic.ini revision --autogenerate -m "description_of_change"
```

---

## 4. Verification & Validation Process

1. **Pre-Migration Safety Checks**:
   - Connection validation against PostgreSQL port 5432.
   - Verification that no locks are held on existing tables.
2. **Schema Introspection**:
   - Execution of `alembic upgrade head` verified that all 48 tables and their corresponding foreign key constraints, indexes, and unique constraints were created.
3. **Automated Test Validation**:
   - Both the development database (`athlete_mgmt`) and testing database (`athlete_mgmt_test`) were migrated.
   - Pytest executes transactional rollbacks (`rollback()`) per test fixture to guarantee zero state cross-contamination.
