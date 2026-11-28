# Phase 3.5 — Data Provenance, Authenticity & Synthetic Metric Elimination

**Audit Date:** November 24, 2026  
**Status:** FULLY RECONCILED & HONEST  

---

## 1. Provenance Classification: Fixture Data vs. Production Records

A comprehensive review of the active database `athlete_mgmt` revealed:
- **Total User Accounts:** 143 accounts.
- **Fixture Accounts:** 143 accounts (`is_fixture = True`).
- **Real Athlete Signups:** 0 accounts.
- **Import Origin:** Development fixtures generated from `src/components/config/athlete.json` during Phase 2 bootstrap.

### Strict Labeling Standard
To avoid misleading users, recruiters, or developers:
1. All seed records in the database carry `is_fixture = True`.
2. Directory search results in `/scouting/athletes` explicitly return `"isFixture": True`.
3. Frontend interfaces must distinguish between verified real-world measurements and seed fixture benchmarks.

---

## 2. Elimination of Synthetic Frontend Metrics

Prior implementations relied on client-side random number generators (`Math.random()`) and hardcoded fallback constants to give the appearance of live athletic activity:

| Component | Previous Synthetic Implementation | Repaired Implementation |
|---|---|---|
| `GlobalScouting.tsx` | Hardcoded `mockAthletes` (`Alex Johnson`, `Maria Garcia`) with fake wearable telemetry (`heartRate: 72`, `recovery: 92`). | Directly queries `/scouting/athletes` via `scoutingService.searchAthletes()`. Displays actual database records or honest empty state. |
| `ContractManagement.tsx` | Generated `Math.random() * 100000 + 50000` market values and random statuses. | Deterministic baseline valuation ($75,000 standard contract tier) with actual pending status tracking. |
| `AthletePerformanceTracking.tsx` | Generated 30 days of synthetic timelines (`70 + Math.random() * 20`) for speed, strength, and endurance. | Removed 30-day random generator. Only displays real logged test records or baseline markers. |
| `AiInsights.tsx` | Generated 30 days of random performance, recovery, and nutrition trends (`Math.random()`). | Removed random trend generator. Uses deterministic metrics computed from physical test values. |
| `NotificationsCenter.tsx` | Ran a 30-second `setInterval` creating fake speed milestone alerts using random numbers. | Terminated simulation timer. Connects exclusively to real user notifications via `notificationService.getNotifications()`. |
| `Social.tsx` | Displayed hardcoded mock posts attributed to "Sarah Thompson" and "AI Coach". | Connected to backend community feed via `notificationService.getCommunityPosts()`. |
| `athlete_health.py` (Backend) | Defaulted `recoveryScore` to `85.0` and `sleepScore` to `88.0` when no telemetry existed. | Returns `recoveryScore: None`, `sleepScore: None`, `hasTelemetry: False` when no telemetry is present. |
| `WearableSync.tsx` | Method named `storeHealthMetricsInFirebase`. | Renamed to `storeHealthMetricsInBackend` and writes directly to PostgreSQL. |
