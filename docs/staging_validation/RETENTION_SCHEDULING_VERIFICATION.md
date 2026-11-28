# Retention Scheduling Verification Report
## Athlete Management Platform | Staging Pre-Provisioning Safety Audit

**Audit Date:** 2026-11-27T07:45:00Z  
**Inspected Code:** `backend/app/analytics/quality.py`, `backend/app/cli/`

---

## 1. CLI Verification Result

- **Previously Documented Command:** `python -m backend.app.cli.purge_rejections` (in `BACKUP_AND_RECOVERY_REPORT.md`).
- **Verification Finding:** `backend/app/cli/` contains **only** `__init__.py` and `migrate.py`. `backend/app/cli/purge_rejections.py` **does not exist**, so the previously documented command would fail with `ModuleNotFoundError`.
- **Correction:** Removed the non-existent CLI reference from `BACKUP_AND_RECOVERY_REPORT.md`.

---

## 2. Retention Function Verification

- `DataQualityFramework.purge_expired_rejections(db: Session, retention_days: int = 30) -> int` exists in `backend/app/analytics/quality.py` and deletes `DataQualityRejection` rows where `rejected_at < now(UTC) - timedelta(days=retention_days)`.
- **Scheduling Status:** **NOT SCHEDULED.** No cron job, systemd timer, or background worker invokes it.

---

## 3. Safe Host-Native Scheduling Example (Not Activated)

No scheduler has been installed or activated because no staging server exists. When provisioning a Linux staging host, use `systemd` timer + service (or cron with `flock`) executing inside the application `.venv`:

```ini
# /etc/systemd/system/athlete-retention.service (Reference Only — Do Not Activate Yet)
[Unit]
Description=Athlete Management Expired Rejection Purge
After=postgresql.service

[Service]
Type=oneshot
User=athlete
Group=athlete
WorkingDirectory=/opt/athlete-management/app
EnvironmentFile=/opt/athlete-management/app/.env
ExecStart=/usr/bin/flock -n /var/lock/athlete_retention.lock /opt/athlete-management/app/.venv/bin/python -c "from backend.app.database.session import SessionLocal; from backend.app.analytics.quality import DataQualityFramework; db=SessionLocal(); n=DataQualityFramework.purge_expired_rejections(db, retention_days=30); print(f'Purged {n} records'); db.close()"
StandardOutput=append:/var/log/athlete/retention.log
StandardError=append:/var/log/athlete/retention.log
```
- Uses the `.venv` Python interpreter and loads secrets via `EnvironmentFile` (`chmod 600`).
- Uses `flock -n` to prevent concurrent overlapping executions.
- Logs only record count (no sensitive payloads) and exits non-zero on Python/DB failure.
- Idempotent (safe to re-run).
