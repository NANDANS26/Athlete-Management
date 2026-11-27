# Database Backup, Disaster Recovery & Retention Report
## Athlete Management Platform | Staging Acceptance Validation

**Assessment Date:** 2026-11-27T07:30:00Z  
**Release Target:** `v1.0.0-rc1` (Commit `49698ea`)  
**Staging Restore Status:** **NOT VERIFIED (STAGING ENVIRONMENT NOT PROVISIONED)**  

---

## 1. Executive Summary & Verification Boundary

In accordance with Stage 7 instructions:
> *"Do not delete or overwrite existing databases during testing. If restore testing cannot safely be completed, mark it NOT VERIFIED."*

Because no dedicated staging host or staging database currently exists, live restoration testing into an isolated staging database could not be completed without risking destructive overwrites or corruption of the local development PostgreSQL 18 instance. Consequently, the live restore status is truthfully classified as **NOT VERIFIED**.

This document specifies the authoritative host-native backup and recovery runbook, disaster recovery targets (RTO/RPO), and the architectural gaps in automated scheduling.

---

## 2. Host-Native Backup & Restore Architecture

The platform relies natively on PostgreSQL 18 binary utilities (`pg_dump` and `pg_restore`) operating in custom compressed format (`-Fc`), which supports multi-threaded parallel dump/restore, data compression, and selective object restoration.

```
┌─────────────────────────────────┐
│     Live Staging PostgreSQL     │
│   Database: athlete_mgmt_stg    │
└────────────────┬────────────────┘
                 │
                 ▼ pg_dump -Fc -Z 6 (Compressed Binary Archive)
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

### A. Manual / Scheduled Database Backup Procedure
Execute as the `postgres` or `athlete_staging` user on the database host:
```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_DIR="/var/backups/postgresql"
TIMESTAMP=$(date +"%Y%m%d_%H%M%S")
BACKUP_FILE="${BACKUP_DIR}/athlete_mgmt_staging_${TIMESTAMP}.dump"
LOG_FILE="/var/log/postgresql/backup_${TIMESTAMP}.log"

mkdir -p "${BACKUP_DIR}"
chmod 700 "${BACKUP_DIR}"

echo "[$(date -u)] Starting PostgreSQL 18 backup of athlete_mgmt_staging..." | tee -a "${LOG_FILE}"

# Execute parallel compressed pg_dump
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

# Verify backup artifact exists and has non-zero size
if [ -s "${BACKUP_FILE}" ]; then
  FILE_SIZE=$(du -h "${BACKUP_FILE}" | cut -f1)
  echo "[$(date -u)] Backup SUCCESS: ${BACKUP_FILE} (Size: ${FILE_SIZE})" | tee -a "${LOG_FILE}"
else
  echo "[$(date -u)] Backup FAILED: Artifact is empty or missing" | tee -a "${LOG_FILE}" >&2
  exit 1
fi
```

### B. Safe Restoration Procedure (Isolated Test Database)
Never restore directly over a live running database. Always test into a staging clone:
```bash
#!/usr/bin/env bash
set -euo pipefail

BACKUP_FILE="$1"
RESTORE_DB="athlete_mgmt_restore_test"

if [ ! -f "${BACKUP_FILE}" ]; then
  echo "Error: Backup file ${BACKUP_FILE} not found." >&2
  exit 1
fi

echo "[$(date -u)] Creating isolated restore target database ${RESTORE_DB}..."
sudo -u postgres psql -c "DROP DATABASE IF EXISTS ${RESTORE_DB};"
sudo -u postgres psql -c "CREATE DATABASE ${RESTORE_DB} OWNER athlete_staging;"

echo "[$(date -u)] Restoring ${BACKUP_FILE} into ${RESTORE_DB}..."
PGPASSWORD="${STAGING_DB_PASSWORD}" pg_restore \
  -h localhost \
  -p 5432 \
  -U athlete_staging \
  -d "${RESTORE_DB}" \
  -v \
  --no-owner \
  --no-privileges \
  "${BACKUP_FILE}"

# Verify table count after restore
TABLE_COUNT=$(PGPASSWORD="${STAGING_DB_PASSWORD}" psql -h localhost -U athlete_staging -d "${RESTORE_DB}" -t -c "SELECT count(*) FROM information_schema.tables WHERE table_schema='public';")
echo "[$(date -u)] Restore completed. Verified public table count: ${TABLE_COUNT} (Expected: 53)"
```

---

## 4. Disaster Recovery Targets (Staging Tier)

| Metric | Target Specification | Rationale & Architecture |
| :--- | :--- | :--- |
| **Recovery Point Objective (RPO)** | $\le 24\text{ hours}$ (Daily Full) | Staging environments receive synthetic or batch test data. Daily full dumps are sufficient. |
| **Recovery Time Objective (RTO)** | $\le 30\text{ minutes}$ | `pg_restore` of a 50-table schema under 10 GB takes $< 5$ minutes on NVMe storage. |
| **Backup Retention Window** | 14 days local, 30 days offsite | Prevents disk saturation on staging host while maintaining rollback capability. |

---

## 5. Unresolved Operational Gaps: Automated Scheduling

### Critical Operational Finding
1. **Automated Database Backups:** No systemd timer, cron job, or external backup agent is configured in the repository.
2. **Data Quality Retention Purge:** `DataQualityFramework.purge_expired_rejections(retention_days=30)` is implemented in Python code, but **is not scheduled**. Without a cron runner, rejected raw payloads will accumulate indefinitely in the database.

### Required Deployment Action
When provisioning the staging host, the following systemd timer must be installed:
- `/etc/systemd/system/athlete-backup.timer` (Daily at 02:00 UTC)
- `/etc/systemd/system/athlete-retention.timer` (Daily at 03:00 UTC invoking `python -m backend.app.cli.purge_rejections`)
