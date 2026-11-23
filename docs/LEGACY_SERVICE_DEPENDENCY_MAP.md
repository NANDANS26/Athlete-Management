# Legacy Service Dependency Map & Redundancy Audit
**Document:** `docs/LEGACY_SERVICE_DEPENDENCY_MAP.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. Discovered Services & Service Dependency Map

The following matrix documents every external service, client library, and internal service module discovered in the codebase, along with its calling components, authentication mechanism, and operational reality.

| Service Identifier | Module Path | Consuming Components | Auth / Secrets Mechanism | Operational Reality |
|:---|:---|:---|:---|:---|
| **Firebase Auth** | `src/components/config/firebase.ts` | `Login.tsx`, `SignUp.tsx`, `AthleteDashboard.tsx`, `RecruiterDashboard.tsx` | `VITE_FIREBASE_API_KEY`, `VITE_FIREBASE_AUTH_DOMAIN` | **Real integration** with Google Identity Toolkit. |
| **Cloud Firestore** | `src/components/config/firebase.ts` | `AthleteRegistration.tsx`, `RecruiterRegistration.tsx`, `AthleteOnboarding.tsx`, `ScheduleJourney.tsx` | Project ID + Client SDK rules | **Real integration** for profile CRUD; contains critical authorization leaks in rules. |
| **Realtime Database** | `src/components/config/firebase.ts` | `src/components/services/wearableStore.ts` | `databaseURL` via `VITE_FIREBASE_PROJECT_ID` | **Real integration** streaming simulated/random metrics. |
| **Gemini AI Service (Primary)** | `src/components/services/gemini.ts` | `AthleteOnboarding.tsx`, `Nutrition.tsx`, `TrainingPlans.tsx`, `InjuryPrevention.tsx` | `VITE_GEMINI_API_KEY` directly in browser | **Real API calls** with markdown stripping and hardcoded fallback defaults. |
| **Gemini AI Service (Legacy)** | `src/services/gemini.ts` | *Unused / Orphaned* | `VITE_GEMINI_API_KEY` | **Duplicate implementation** returning markdown strings instead of JSON. |
| **Google Fit Client** | `src/components/services/googleFit.ts` | `WearableSync.tsx`, `GoogleFitCallback.tsx` | `VITE_GOOGLE_FIT_CLIENT_ID`, `VITE_GOOGLE_FIT_CLIENT_SECRET` | **Security Failure:** Client secret exchanged directly in client-side POST. |
| **Google Fit Utils** | `src/components/utils/googleFit.ts` | *Unused / Orphaned* | Bearer Token in memory | **Duplicate implementation** of dataset aggregation. |
| **Strava OAuth Callback** | `src/components/auth/StravaCallback.tsx` | `WearableSync.tsx` (via popup `postMessage`) | Client-side OAuth authorization code | **Partial:** Popup exchanges window messages; no token exchange backend. |
| **Web Bluetooth** | `src/components/Athlete/WearableSync.tsx` | `WearableSync.tsx` | Browser Web Bluetooth API | **Experimental:** Basic heart rate GATT service discovery; falls back to random data. |
| **Supabase SDK** | `package.json` | *None* | None | **Dead Dependency:** Installed package without a single import. |

---

## 2. Redundancy and Duplication Analysis

### Redundancy 1: Duplicate Gemini Service
- **File A:** `src/components/services/gemini.ts` (410 lines)
  - Exports: `getPerformancePredictions`, `generateNutritionPlan`, `generateTrainingPlan`, `getNutritionSuggestions`, `getInjuryRiskAssessment`, `getRecoveryPlan`, `getTrainingRecommendations`.
  - Parses response as JSON; implements hardcoded fallbacks.
- **File B:** `src/services/gemini.ts` (81 lines)
  - Exports: `generateNutritionPlan`, `generateTrainingPlan`.
  - Returns raw unparsed markdown text.
- **Remediation Plan:** Consolidate all AI prompt engineering and inference on the Python FastAPI backend (`backend/app/modules/ai/`). Frontend should call uniform backend endpoints.

### Redundancy 2: Duplicate Google Fit Handlers
- **File A:** `src/components/services/googleFit.ts` (181 lines)
  - Contains OAuth code exchange (`exchangeCodeForToken`), token refresh (`refreshOAuthToken`), and dataset query logic.
- **File B:** `src/components/utils/googleFit.ts` (149 lines)
  - Contains duplicate interface definitions and overlapping `fetchGoogleFitData` implementation with 5-minute bucket aggregation.
- **Remediation Plan:** Move OAuth authorization code exchange, token refresh, and Google Fit REST sync to the backend (`backend/app/modules/integrations/google_fit.py`). Store refresh tokens securely in PostgreSQL with encryption.

### Redundancy 3: State Store vs Direct Firestore Calls
- `src/components/services/wearableStore.ts` maintains a Zustand store with `persist` middleware in `localStorage`, while also pushing to Firebase Realtime Database.
- In `src/components/Athlete/WearableSync.tsx`, data is simultaneously written to Firestore under `users/{userId}/healthMetrics/latest`.
- **Finding:** Health metrics are fragmented across three separate storage layers: LocalStorage, Firestore, and Realtime Database.
