# Phase 8: Data Quality Framework & Lineage Traceability
**Athlete Management Platform — Production Data Governance Specification**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Infrastructure:** Native Host (Python 3.11 + FastAPI + PostgreSQL 18) — Zero Docker

---

## 1. Data Quality Framework

The `DataQualityFramework` (`backend/app/analytics/quality.py`) audits incoming telemetry and longitudinal series across five standardized data quality states:

```
[ Ingested Telemetry ]
          |
          v
   +--------------+   Plausibility Failure
   | Temporal /   |-------------------------> [ rejected ]
   | Bounds Check |                           - Logged to data_quality_rejections
   +--------------+                           - Preserves full raw JSON
          |
          | Passed
          v
   +--------------+   Missing Secondary Fields (HR / Elevation)
   | Field        |-------------------------> [ incomplete ]
   | Completeness |
   +--------------+
          |
          | Complete
          v
   +--------------+   Connection Inactive > 7 Days
   | Staleness    |-------------------------> [ stale ]
   | Check        |
   +--------------+
          |
          | Active (< 7 Days)
          v
     [ valid ]
```

### 1.1 The Five Quality States:
1. **`valid`**: Passed all physical plausibility, duration, and temporal checks with complete fields.
2. **`incomplete`**: Valid core metrics but missing optional telemetry (e.g. elevation or heart rate sensor data).
3. **`rejected`**: Failed physiological limits (duration $> 24$h, negative distance, heart rate $> 250$ bpm); diverted to audit log.
4. **`needs_review`**: Unusually high rejection rate ($> 20\%$) indicating hardware malfunction or calibration drift.
5. **`stale`**: Active connection has not synced fresh telemetry within the past 7 days.

### 1.2 Overall Quality Scoring Algorithm
$$\text{Quality Score (\%)} = \left(\frac{\text{Valid Activities}}{\text{Total Activities Ingested} + \text{Total Rejections}}\right) \times 100$$

---

## 2. Zero Silent Data Dropping Policy

When corrupt, corrupted, or glitched GPS/sensor data arrives:
1. The record is rejected from the analytics pipeline to avoid distorting ACWR and training loads.
2. It is saved to `data_quality_rejections` with:
   - `athlete_id`
   - `provider`
   - `record_type` (`activity`, `heart_rate`, `sleep`)
   - `reason` (e.g. `Duration exceeds plausible single-session limit (24 hours)`)
   - `raw_payload` (Original, untouched vendor JSON payload)
   - `rejected_at` (UTC timestamp)

---

## 3. Data Lineage & Provenance Service

The `DataLineageService` (`backend/app/analytics/lineage.py`) provides complete end-to-end auditability from high-level dashboard metrics back to originating sensors:

### Lineage Audit Structure:
```json
{
  "athlete_id": "0df837bc-5b4d-4007-...",
  "pipeline_version": "2.1.0",
  "activity_lineage": [
    {
      "source_provider": "strava",
      "record_count": 42,
      "first_observation": "2026-10-15T08:30:00Z",
      "latest_observation": "2026-11-26T07:15:00Z",
      "canonical_units": {
        "duration": "seconds",
        "distance": "meters",
        "elevation": "meters",
        "heart_rate": "bpm",
        "calories": "kcal"
      }
    }
  ],
  "performance_lineage": [
    {
      "provenance_type": "coach_verified",
      "record_count": 8,
      "first_test": "2026-09-01T10:00:00Z",
      "latest_test": "2026-11-20T14:30:00Z",
      "verification_policy": "Coach verified or manual self-entry"
    }
  ],
  "recent_sync_audits": [
    {
      "sync_id": "9901d8e1-...",
      "provider": "strava",
      "sync_type": "manual",
      "status": "success",
      "records_inserted": 2,
      "records_rejected": 0,
      "correlation_id": "3e003634-119a-4f58-8c5f-8ebc37dc7c0c"
    }
  ],
  "provenance_statement": "All performance indicators are derived from empirical observations. Synthetic combine benchmarks are strictly segregated and excluded from athlete historical lineages."
}
```
