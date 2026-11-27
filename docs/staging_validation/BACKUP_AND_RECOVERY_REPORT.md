# Database Backup, Disaster Recovery & Retention Report
## Athlete Management Platform | Staging Acceptance Validation

**Assessment Date:** 2026-11-27T07:30:00Z (Updated during Pre-Provisioning Safety Audit)  
**Release Target:** `v1.0.0-rc1` (Commit `49698ea`)  
**Staging Restore Status:** **NOT VERIFIED (STAGING ENVIRONMENT NOT PROVISIONED)**  

---

## 1. Executive Summary & Verification Boundary

In accordance with Stage 7 and Pre-Provisioning Safety Audit instructions:
> *"Never drop, overwrite, or reset an existing database. If restore testing cannot safely be completed, mark it NOT VERIFIED."*

Because no dedicated staging host or staging database currently exists, live restoration testing into an isolated staging database could not be completed. Consequently:
- **Backup Design:** Documented below.
- **Backup Script Implementation:** Reference script provided below (not yet deployed).
- **Actual Executed Backup (Staging):** **NOT EXECUTED** (no staging database exists).
- **Actual Restore Verification (Staging):** **NOT VERIFIED**.

---

## 2. Host-Native Backup & Restore Architecture

The platform relies natively on PostgreSQL 18 binary utilities (`pg_dump` and `pg_restore`) operating in custom compressed format (`-Fc`), which produces a single-file compressed binary archive supporting selective object restoration and `pg_restore` parallel restore jobs (`-j`). *(Note: `pg_dump -Fc` itself executes single-threaded; multi-threaded parallel dumping requires directory format `-Fd -j N`.)*

```
┌─────────────────────────────────┐
│     Live Staging PostgreSQL     │
│   Database: athlete_mgmt_stg    │
└────────────────┬────────────────┘
                 │
                 ▼ pg_dump -Fc -Z 6 (Single-Thread Compressed Custom Archive)
┌─────────────────────────────────┐
│     Local Backup Storage        │
│   /var/backups/postgresql/      │
│   athlete_mgmt_YYYYMMDD_HHMM.dump
└────────────────┬────────────────┘
                 │
                 ▼ Offsite Sync (rsync / GCS / S3)
┌─────────────────────────────────┐
│   Encrypted Remote Storage      │
│    (30-Day Retention Window)    │
└─────────────────────────────────┘
```

---

## 3. Operational Runbook: Host-Native Procedures

### A. Manual / Scheduled Database Backup Procedure (Reference Script)
Execute as the `postgres` or `athlete_staging` user on the database host:
```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/postgresql"
TIMESTAMP=$(date -u +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/athlete_mgmt_staging_${TIMESTAMP}.dump"
LOG_FILE="/var/log/postgresql/backup_${TIMESTAMP}.log"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

echo "[$(date -u)] Starting PostgreSQL 18 custom-format backup of athlete_mgmt_staging..." | tee -a "${LOG_FILE}"

# Execute single-process compressed pg_dump (-Fc)
PGPASSWORD="${STAGING_DB_PASSWORD}" pg_dump \
  -h localhost \
  -p 5432 \
  -U athlete_staging \
  -d athlete_mgmt_staging \
  -Fc \
  -Z 6 \
  -v \
  -f "${BACKUP_FILE}" 2>> "${LOG_FILE}"

# Set restricted permissions on backup artifact
chmod 600 "${BACKUP_FILE}"

# Verify backup artifact exists, is non-empty, and is readable by pg_restore
if [ -s "${BACKUP_FILE}" ] && pg_restore -l "${BACKUP_FILE}" > /dev/null 2>&1; then
  FILE_SIZE=$(du -h "${BACKUP_FILE}" | cut -f1)
  echo "[$(date -u)] Backup SUCCESS: ${BACKUP_FILE} (Size: ${FILE_SIZE})" | tee -a "${LOG_FILE}"
else
  echo "[$(date -u)] Backup FAILED: Artifact is missing, empty, or corrupted" | tee -a "${LOG_FILE}" >&2
  exit 1
fi
```

### B. Safe Non-Destructive Restoration Procedure (Isolated Test Database)
This procedure **never drops, overwrites, or resets** any existing database. It requires an explicitly named, non-existent isolated test database and refuses known production or development database names:

```bash
#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -ne 2 ]; then
  echo "Usage: $0 <backup_file.dump> <new_isolated_test_db_name>" >&2
  exit 1
fi

BACKUP_FILE="$1"
RESTORE_DB="$2"

# 1. Require a verified, readable backup artifact
if [ ! -s "${BACKUP_FILE}" ] || ! pg_restore -l "${BACKUP_FILE}" > /dev/null 2>&1; then
  echo "ERROR: Backup artifact '${BACKUP_FILE}' is missing, empty, or invalid." >&2
  exit 1
fi

# 2. Refuse production and known development database names
FORBIDDEN_DBS=("postgres" "template0" "template1" "athlete_mgmt" "athlete_management" "athlete_mgmt_prod" "athlete_mgmt_production" "athlete_mgmt_dev" "athlete_mgmt_staging")
for forbidden in "${FORBIDDEN_DBS[@]}"; do
  if [ "${RESTORE_DB}" = "${forbidden}" ]; then
    echo "ERROR: Refusing to restore into protected/reserved database name '${RESTORE_DB}'." >&2
    exit 1
  fi
done

# Validate identifier characters to prevent SQL injection
if [[ ! "${RESTORE_DB}" =~ ^[a-zA-Z0-9_]+$ ]]; then
  echo "ERROR: Database name '${RESTORE_DB}' contains invalid characters." >&2
  exit 1
fi

# 3. Refuse to continue if the target database already exists
EXISTS=$(sudo -u postgres psql -tAc "SELECT 1 FROM pg_database WHERE datname='${RESTORE_DB}';")
if [ "${EXISTS}" = "1" ]; then
  echo "ERROR: Target database '${RESTORE_DB}' already exists. Refusing to drop or overwrite." >&2
  exit 1
fi

# 4. Create new isolated database
echo "[$(date -u)] Creating new isolated test database '${RESTORE_DB}'..."
sudo -u postgres psql -c "CREATE DATABASE \"${RESTORE_DB}\" OWNER athlete_staging;"

# 5. Restore into the new isolated database
echo "[$(date -u)] Restoring '${BACKUP_FILE}' into '${RESTORE_DB}'..."
PGPASSWORD="${STAGING_DB_PASSWORD}" pg_restore \
  -h localhost \
  -p 5432 \
  -U athlete_staging \
  -d "${RESTORE_DB}" \
  -v \
  --no-owner \
  --no-privileges \
  "${BACKUP_FILE}"

# 6. Check expected schema table count and Alembic migration revision
TABLE_COUNT=$(PGPASSWORD="${STAGING_DB_PASSWORD}" psql -h localhost -U athlete_staging -d "${RESTORE_DB}" -tAc "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';")
ALEMBIC_REV=$(PGPASSWORD="${STAGING_DB_PASSWORD}" psql -h localhost -U athlete_staging -d "${RESTORE_DB}" -tAc "SELECT version_num FROM alembic_version LIMIT 1;")

echo "[$(date -u)] Restore Verification Report:"
echo "  Target Database : ${RESTORE_DB}"
echo "  Public Tables   : ${TABLE_COUNT} (Expected: 53)"
echo "  Alembic Revision: ${ALEMBIC_REV} (Expected: e7f8a91b2c3d)"

if [ "${TABLE_COUNT}" -lt 53 ] || [ "${ALEMBIC_REV}" != "e7f8a91b2c3d" ]; then
  echo "ERROR: Restored schema or migration revision mismatch!" >&2
  exit 1
fi

echo "[$(date -u)] Restore verification PASSED."
```

---

## 4. Disaster Recovery Design Targets (Unmeasured)

> **Disclosure:** No staging backup or restore drill has been executed yet. The metrics below are **unmeasured architectural design targets**, not achieved SLAs.

| Metric | Target Specification | Rationale & Measurement Status |
| :--- | :--- | :--- |
| **Recovery Point Objective (RPO)** | $\le 24\text{ hours}$ (Design Target) | Assumes daily scheduled full dumps. **Not yet measured.** |
| **Recovery Time Objective (RTO)** | $\le 30\text{ minutes}$ (Design Target) | Assumes fast NVMe restore of small staging dataset. **Not yet measured.** |
| **Backup Retention Window** | 14 days local, 30 days offsite | Prevents disk saturation on staging host. **Not yet configured.** |

---

## 5. Unresolved Operational Gaps: Automated Scheduling

### Critical Operational Findings
1. **Automated Database Backups:** No systemd timer, cron job, or backup agent is installed or active.
2. **Data Quality Retention Purge:** `DataQualityFramework.purge_expired_rejections(db, retention_days=30)` exists in `backend/app/analytics/quality.py`, but **no CLI entrypoint (`backend.app.cli.purge_rejections`) exists** and **no host scheduler is configured**.

### Safe Host-Native Scheduling Example (Not Activated)
Once a staging host is provisioned, schedule a `systemd` timer or cron job with `flock` locking (to prevent overlapping runs) invoking the application's virtual environment directly:
```bash
# Example /etc/cron.d/athlete-retention (Do NOT activate until staging host exists)
# Runs daily at 03:00 UTC with flock lock and strict error exit
0 3 * * * athlete /usr/bin/flock -n /var/lock/athlete_retention.lock /bin/bash -c 'set -euo pipefail; set -a; source /opt/athlete-management/app/.env; set +a; /opt/athlete-management/app/.venv/bin/python -c "from backend.app.database.session import SessionLocal; from backend.app.analytics.quality import DataQualityFramework; db=SessionLocal(); count=DataQualityFramework.purge_expired_rejections(db, retention_days=30); print(f\"Purged {count} expired rejections\"); db.close()" >> /var/log/athlete/retention.log 2>&1'
```
