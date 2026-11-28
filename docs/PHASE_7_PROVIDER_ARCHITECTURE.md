# Phase 7: Wearable Integration & Provider Architecture
**Athlete Management Platform — Production Architecture Specification**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Infrastructure:** Native Host (Python 3.11 + FastAPI + PostgreSQL 18) — Zero Docker

---

## 1. Executive Summary

Phase 7 establishes a provider-independent, enterprise-grade wearable integration architecture for the Athlete Management Platform. Rather than coupling backend logic directly to vendor-specific APIs or simulating imaginary device hardware, this platform introduces:
1. **A Modular Provider Registry Pattern** (`BaseWearableProvider`, `ProviderRegistry`).
2. **First-Party Direct Cloud OAuth 2.0 Integrations** for platforms with public REST APIs (Strava API v3, Google Health).
3. **Structured Ingestion Contracts for Mobile Companion Bridges** (Android Health Connect, Apple HealthKit) where browser execution is physically impossible without native mobile client execution.
4. **Normalized SI Telemetry Pipelines** converting heterogenous vendor representations into canonical SI units.
5. **Deterministic Background Sync & Workload Analytics** (Acute:Chronic Workload Ratio with strict non-diagnostic disclaimers).

---

## 2. Architectural Boundaries & System Topology

The wearable architecture separates data collection into three distinct architectural models:

```
[ External Cloud Ecosystems ]
      | (OAuth 2.0 Webhook / REST)
      v
+-------------------------------------------------------------------------+
| FastAPI Ingestion Core                                                 |
|                                                                         |
|  +--------------------+   +---------------------+   +----------------+ |
|  |   StravaAdapter    |   | GoogleHealthAdapter |   | Other REST     | |
|  +--------------------+   +---------------------+   +----------------+ |
|            |                         |                       |         |
|            +-------------------------+-----------------------+         |
|                                      v                                 |
|                         [ ProviderRegistry ]                            |
|                                      |                                 |
|                                      v                                 |
|                            [ Ingestion Engine ]                        |
|                                      |                                 |
|  +-----------------------------------+-------------------------------+ |
|  |                                                                   | |
|  v                                                                   v |
| [ Mobile Bridge Endpoint ]                           [ Workload Engine ]|
|  - /health-connect/ingest                             - Acute Load (7d)|
|  - /healthkit/ingest                                  - Chronic (28d)  |
|  (Delivered by native mobile bridges)                 - ACWR Ratio     |
+-------------------------------------------------------------------------+
                                      |
                                      v
                        [ PostgreSQL 18 Storage ]
                         - oauth_states (CSRF)
                         - wearable_connections (Encrypted Tokens)
                         - wearable_activities (Canonical SI)
                         - wearable_sync_logs (Audit Trail)
                         - data_quality_rejections (Zero Dropped Data)
```

---

## 3. Provider Registry & Adapter Contracts

### 3.1 `BaseWearableProvider` Abstract Interface
Defined in `backend/app/integrations/base.py`, all adapters adhere to an immutable interface:

```python
class BaseWearableProvider(ABC):
    @property
    @abstractmethod
    def provider_name(self) -> str: ...

    @property
    @abstractmethod
    def display_name(self) -> str: ...

    @property
    @abstractmethod
    def is_configured(self) -> bool: ...

    @abstractmethod
    def get_authorization_url(self, athlete_id: uuid.UUID, state: str, redirect_uri: Optional[str] = None) -> str: ...

    @abstractmethod
    def exchange_code_for_tokens(self, code: str, redirect_uri: Optional[str] = None) -> TokenBundle: ...

    @abstractmethod
    def refresh_access_token(self, refresh_token: str) -> TokenBundle: ...

    @abstractmethod
    def revoke_access(self, access_token: str) -> bool: ...

    @abstractmethod
    def fetch_activities(self, access_token: str, after_timestamp: Optional[datetime] = None, limit: int = 50) -> List[RawActivityData]: ...

    @abstractmethod
    def fetch_health_metrics(self, access_token: str, start_date: datetime, end_date: datetime) -> List[RawHealthMetricData]: ...
```

### 3.2 Canonical Data Transfer Objects (DTOs)
All incoming telemetry is converted immediately into SI standard measurements:
- **`RawActivityData`**:
  - `provider_activity_id`: Vendor string ID.
  - `activity_name`: String description.
  - `sport_type`: Standardized sport token (`Run`, `Ride`, `Workout`, `Swim`).
  - `start_time`: UTC ISO-8601 `datetime`.
  - `duration_seconds`: Integer elapsed seconds.
  - `distance_meters`: Float meters (converted from miles, yards, or km).
  - `elevation_gain_meters`: Float vertical gain in meters.
  - `avg_heart_rate`: Integer beats per minute.
  - `max_heart_rate`: Integer beats per minute.
  - `calories`: Float kilocalories.
  - `training_load`: Float calculated TRIMP or provider training impulse.
  - `raw_payload`: Complete unmanipulated vendor JSON for immutable auditability.

---

## 4. Provider Implementation Inventory

### 4.1 Strava (`StravaAdapter`)
- **Protocol:** OAuth 2.0 Authorization Code Grant with Refresh Token rotation.
- **Endpoints:**
  - Authorization: `https://www.strava.com/oauth/authorize`
  - Token Exchange: `https://www.strava.com/oauth/token`
  - Deauthorization: `https://www.strava.com/oauth/deauthorize`
  - Activity Feed: `https://www.strava.com/api/v3/athlete/activities`
- **Scopes:** `read,activity:read_all`
- **Webhook Handshake:** Responds to `hub.mode=subscribe` challenge validation and processes asynchronous `activity.create` / `activity.update` push events.

### 4.2 Google Health (`GoogleHealthAdapter`)
- **Protocol:** Google Identity Services OAuth 2.0.
- **Endpoints:**
  - Authorization: `https://accounts.google.com/o/oauth2/v2/auth`
  - Token Exchange: `https://oauth2.googleapis.com/token`
  - Revocation: `https://oauth2.googleapis.com/revoke`
- **Scopes:** `https://www.googleapis.com/auth/fitness.activity.read`, `https://www.googleapis.com/auth/fitness.heart_rate.read`
- **Data Categories:** Aggregate daily steps, session activities, resting heart rate baselines.

### 4.3 Android Health Connect Bridge (`HealthConnectClientContract`)
- **Architectural Boundary:** Health Connect is a device-local Android subsystem with zero public cloud web endpoints. Web applications cannot directly communicate with on-device SQLite databases or Android IPC binders.
- **Ingestion Contract:** Ingested via native mobile bridge client to `/api/v1/integrations/health-connect/ingest`.
- **Payload Structure:** `HealthConnectIngestPayload` validating manufacturer, model, steps, resting HR, exercise sessions, and sleep records.

### 4.4 Apple HealthKit Bridge (`HealthKitClientContract`)
- **Architectural Boundary:** Apple HealthKit strictly forbids cloud APIs; data is accessible solely via Swift/Objective-C `HKHealthStore` queries on iOS/watchOS devices.
- **Ingestion Contract:** Ingested via companion iOS client to `/api/v1/integrations/healthkit/ingest`.
- **Payload Structure:** `HealthKitIngestPayload` validating app version, device model, `HKWorkoutRecord` entries, and `HKQuantitySample` biometrics.

---

## 5. Host Configuration Status & Truthful Degradation

The platform strictly respects host environment configuration truthfulness:
- In environments where `STRAVA_CLIENT_ID` or `GOOGLE_HEALTH_CLIENT_ID` are not configured, the frontend displays: `Unconfigured on Host`.
- API calls to initiate OAuth with unconfigured providers return HTTP 400 Bad Request: `Provider credentials are not configured on host. Real external synchronization is currently blocked pending API keys.`
- Mocking or fabricating external vendor syncs is strictly prohibited. The system functions deterministically and safely degrades when third-party cloud credentials are unset.
