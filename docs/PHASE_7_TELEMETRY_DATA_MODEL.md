# Phase 7: Telemetry Data Model & PostgreSQL Schema
**Athlete Management Platform — Database Engineering Specification**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & APPLIED  
**Database:** PostgreSQL 18 | Alembic Revision: `e7f8a91b2c3d`

---

## 1. Schema Expansion Overview

Phase 7 and Phase 8 expanded the PostgreSQL database schema from 48 to 53 tables, fully compliant with native PostgreSQL 18 capabilities, SQLAlchemy 2 Mapped columns, and Alembic migrations.

### Table Inventory Added in Migration `e7f8a91b2c3d`:
1. `oauth_states`: Cryptographic CSRF state validation for external OAuth flows.
2. `wearable_activities`: Normalized SI physical activity and workout sessions.
3. `wearable_sync_logs`: Complete operational audit trail of synchronization jobs.
4. `analytics_insights`: Deterministic rule-based sports science insights with provenance.
5. `data_quality_rejections`: Comprehensive audit log of rejected/implausible records.

---

## 2. Table Specifications

### 2.1 `oauth_states`
Stores transient cryptographic states binding athletes to authorization handshakes.

```sql
CREATE TABLE oauth_states (
    state VARCHAR(128) PRIMARY KEY,
    athlete_id UUID NOT NULL REFERENCES athlete_profiles(id) ON DELETE CASCADE,
    provider VARCHAR(50) NOT NULL,
    redirect_url VARCHAR(500),
    expires_at TIMESTAMPTZ NOT NULL,
    used BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX ix_oauth_states_athlete_id ON oauth_states(athlete_id);
CREATE INDEX ix_oauth_states_provider ON oauth_states(provider);
```

### 2.2 `wearable_activities`
Canonical activity repository normalized into standard SI units.

```sql
CREATE TABLE wearable_activities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    athlete_id UUID NOT NULL REFERENCES athlete_profiles(id) ON DELETE CASCADE,
    provider VARCHAR(50) NOT NULL,
    provider_activity_id VARCHAR(100) NOT NULL,
    activity_name VARCHAR(255) NOT NULL,
    sport_type VARCHAR(50) NOT NULL,
    start_time TIMESTAMPTZ NOT NULL,
    duration_seconds INTEGER NOT NULL,
    distance_meters FLOAT,
    elevation_gain_meters FLOAT,
    avg_heart_rate INTEGER,
    max_heart_rate INTEGER,
    calories FLOAT,
    training_load FLOAT,
    data_quality VARCHAR(30) NOT NULL DEFAULT 'valid',
    raw_payload JSONB,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_athlete_provider_activity UNIQUE (athlete_id, provider, provider_activity_id)
);
CREATE INDEX ix_wearable_activities_athlete_id ON wearable_activities(athlete_id);
CREATE INDEX ix_wearable_activities_provider ON wearable_activities(provider);
CREATE INDEX ix_wearable_activities_start_time ON wearable_activities(start_time);
CREATE INDEX ix_wearable_activities_sport_type ON wearable_activities(sport_type);
```

### 2.3 `wearable_sync_logs`
Audit log of every synchronization run (manual, background, webhook, mobile bridge).

```sql
CREATE TABLE wearable_sync_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    athlete_id UUID NOT NULL REFERENCES athlete_profiles(id) ON DELETE CASCADE,
    provider VARCHAR(50) NOT NULL,
    sync_type VARCHAR(50) NOT NULL,
    status VARCHAR(30) NOT NULL,
    records_discovered INTEGER NOT NULL DEFAULT 0,
    records_inserted INTEGER NOT NULL DEFAULT 0,
    records_updated INTEGER NOT NULL DEFAULT 0,
    records_rejected INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMPTZ,
    error_message TEXT,
    correlation_id VARCHAR(64) NOT NULL
);
CREATE INDEX ix_wearable_sync_logs_athlete_id ON wearable_sync_logs(athlete_id);
CREATE INDEX ix_wearable_sync_logs_provider ON wearable_sync_logs(provider);
CREATE INDEX ix_wearable_sync_logs_correlation_id ON wearable_sync_logs(correlation_id);
```

---

## 3. SI Unit Normalization Standards

To ensure cross-vendor compatibility, all vendor data is mapped into universal physical units:

| Measurement | Raw Vendor Formats | Canonical SI Standard | Conversion Rule |
| :--- | :--- | :--- | :--- |
| **Duration** | Minutes, milliseconds, hh:mm:ss | **Seconds (`int`)** | $s = ms / 1000$ or $min \times 60$ |
| **Distance** | Miles, yards, kilometers | **Meters (`float`)** | $m = mi \times 1609.344$ |
| **Elevation** | Feet, yards | **Meters (`float`)** | $m = ft \times 0.3048$ |
| **Heart Rate** | String / array samples | **Beats Per Minute (`int`)** | Mean of discrete valid samples |
| **Energy** | Joules, Kilojoules | **Kilocalories (`float`)** | $kcal = kJ \times 0.239006$ |
| **Timestamps** | Local time with offset | **UTC ISO-8601 (`timestamptz`)** | Converted to UTC timezone |

---

## 4. Zero Silent Dropping & Data Quality Audits

The system enforces a **Zero Silent Dropping Policy**. When a record fails physiological validation (e.g., duration $> 86,400s$, negative distance, heart rate $> 250$ bpm):
1. It is never silently discarded.
2. It is diverted to `data_quality_rejections` with reason, external ID, and complete unmanipulated raw JSON.
3. The rejection count is incremented in `wearable_sync_logs` and factored into the athlete's data quality score.
