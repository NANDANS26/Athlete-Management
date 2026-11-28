# Phase 7: Synchronization Engine & Webhook Operations
**Athlete Management Platform — Production Operations Specification**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Infrastructure:** Native Host (Python 3.11 + FastAPI + PostgreSQL 18) — Zero Docker

---

## 1. SyncEngine Architecture

The synchronization engine (`SyncEngine` in `backend/app/integrations/sync.py`) coordinates telemetry ingestion across all providers, operating idempotently and resiliently:

```
[ Trigger Event: Manual / Background / Webhook / Bridge ]
                          |
                          v
                 [ Load Connection ]
                          |
         +----------------+----------------+
         |                                 |
         v                                 v
[ Check Token Expiry ]             [ Mobile Bridge ]
         |                         (Direct Payload Delivery)
         |-- Expired? Refresh via          |
         |   Adapter & Persist Encrypted   |
         v                                 v
[ Fetch Provider Activities ]      [ Ingest DTOs ]
         |                                 |
         +----------------+----------------+
                          |
                          v
         [ Plausibility Check (validate_activity_plausibility) ]
                          |
         +----------------+----------------+
         |                                 |
   [ Valid Record ]               [ Implausible Record ]
         |                                 |
         v                                 v
[ Check Existing Activity ]       [ Log to data_quality_rejections ]
         |                        (Increment rejected count)
   +-----+-----+
   |           |
[ Exists ]  [ New ]
   |           |
   v           v
[ Update ]  [ Insert ]
   |           |
   +-----+-----+
         |
         v
[ Update wearable_sync_logs: status='success', counts ]
```

---

## 2. Idempotency Guarantees

Repeated synchronization of the same activity (e.g. from network retries, periodic polling, or repeated webhook delivery) **never duplicates records**:
- **Unique Constraint:** `uq_athlete_provider_activity UNIQUE (athlete_id, provider, provider_activity_id)`
- **In-Place Mutation:** If a record with matching `(athlete_id, provider, provider_activity_id)` already exists, the engine mutates updated metrics (e.g., calibrated distance, revised elapsed duration, training load) in place and increments `records_updated`.
- **Verified by Test:** `test_sync_engine_idempotency_and_update` verifies that running two successive ingestions of the same activity updates rather than duplicates, maintaining a count of exactly 1.

---

## 3. Token Lifecycle & Automatic Refresh

Before making external REST API requests to vendors:
1. `conn.token_expires_at` is evaluated against `now + 5 minutes` buffer.
2. If expired, `conn.encrypted_refresh_token` is decrypted with Fernet.
3. The adapter executes `refresh_access_token(refresh_token)`.
4. The newly acquired token bundle is re-encrypted with Fernet and committed to PostgreSQL in the same transaction.
5. If the refresh token has been revoked by the athlete on the vendor's site, the connection status is updated to `is_connected = False` and an informative error is logged to `wearable_sync_logs`.

---

## 4. Webhook Processing & Background Worker Dispatch

For high-throughput real-time events from providers like Strava:
1. Strava pushes a POST notification containing `owner_id`, `object_type: activity`, `aspect_type: create/update`.
2. The endpoint immediately returns `{"status": "event_received"}` in $< 10$ms to prevent vendor webhook timeouts.
3. FastAPI's native `BackgroundTasks` executes `SyncEngine.sync_connection` in an isolated background thread with a fresh database session.
4. Telemetry is retrieved and normalized without blocking the athlete's interactive browser session.

---

## 5. Mobile Bridge Operations

Because browsers cannot communicate directly with on-device hardware APIs:
- **Android Health Connect:** The companion Android bridge application batches delta records and calls `POST /api/v1/integrations/health-connect/ingest` with bearer token authentication.
- **Apple HealthKit:** The companion iOS bridge application formats workout queries and calls `POST /api/v1/integrations/healthkit/ingest`.
- Both bridges create corresponding entries in `wearable_sync_logs` with `sync_type = "mobile_bridge"` and structured correlation IDs.
