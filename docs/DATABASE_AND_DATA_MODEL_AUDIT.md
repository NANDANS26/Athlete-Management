# Database and Data Model Audit
**Document:** `docs/DATABASE_AND_DATA_MODEL_AUDIT.md`  
**Phase:** 0 — Repository Intelligence & Complete Technical Audit  
**Author:** Principal Software Architect & Technical Auditor  
**Date:** 2026-11-23  

---

## 1. Discovered Legacy Data Stores

The legacy application disperses its state across four disconnected data mechanisms:

```
Legacy Data Stores:
1. Cloud Firestore: Document database for user profiles and onboarding state.
2. Firebase Realtime Database: JSON tree for live telemetry streaming.
3. Static Mock File (athlete.json): 48 KB static JSON file powering Recruiter views.
4. Browser LocalStorage: Persisted Zustand state ('wearable-storage') and OAuth tokens.
```

---

## 2. Cloud Firestore Collections Analysis

### Collection: `athletes/{userId}`
- **Discovered Fields:**
  - `fullName` (string): Athlete full name.
  - `age` (number), `gender` (string).
  - `sport` (string), `position` (string), `country` (string).
  - `height` (number, cm), `weight` (number, kg).
  - `bodyFat` (optional number), `muscleMass` (optional number).
  - `restingHeartRate` (number, bpm), `sleepHours` (number).
  - `pastInjuries` (string), `medicalConditions` (string), `allergies` (string).
  - `trainingGoal` (string), `trainingIntensity` (string).
  - `dietType` (string), `waterIntake` (number), `eatingHabits` (string).
  - `takesSupplements` (boolean), `supplementList` (optional string).
  - `journeyStartDate` (string/date), `preferredTrainingTime` (string), `scheduleSet` (boolean).
  - `onboardingCompleted` (boolean), `createdAt` (ISO string), `updatedAt` (ISO string).
- **Audit Deficiencies:**
  - Highly sensitive medical history (`pastInjuries`, `medicalConditions`) is stored unencrypted in plaintext alongside public profile fields.
  - No normalization between sports and allowed positions.
  - No validation constraints on biometric values (e.g. negative heart rate or weight permitted).
  - Lack of revision history or versioning for updated fitness goals.

### Collection: `recruiters/{userId}`
- **Discovered Fields:**
  - `fullName` (string), `organization` (string), `recruiterType` (string).
  - `sportSpecialization` (string), `experience` (number), `ageGroup` (string).
  - `region` (string), `email` (string), `phone` (string), `goals` (string).
  - `profileComplete` (boolean), `createdAt` (ISO string), `updatedAt` (ISO string).
- **Audit Deficiencies:**
  - No verification of organization legitimacy or recruiter credentials.
  - Recruiter profile directly tied to client-supplied fields without organizational domain validation.

### Collection: `meals/{mealId}`
- **Discovered Fields:** `userId`, `foodName`, `calories`, `protein`, `carbs`, `fats`, `timestamp`.
- **Audit Deficiencies:**
  - Flat collection with client-side query indexing. No automated macro summation.

### Collection: `users/{userId}/healthMetrics/latest`
- **Discovered Fields:** Mirrors `HealthMetrics` interface (`heartRate`, `steps`, `calories`, `sleep`, `hydration`, `stress`, `distance`, `activities`, `activeMinutes`, `timestamp`).
- **Audit Deficiencies:**
  - Overwrites previous metrics on every sync, destroying historical telemetry trends.

---

## 3. Static Mock Dataset: `athlete.json`

The file `src/components/config/athlete.json` contains 20 hardcoded athlete profiles. It is imported by:
- `src/components/Recruiter/AthletePerformanceTracking.tsx`
- `src/components/Recruiter/ContractManagement.tsx`
- `src/components/Athlete/LiveComparison.tsx`

**Sample Mock Record:**
```json
{
  "Name": "Marcus Johnson",
  "Age": 24,
  "Height (cm)": 188,
  "Weight (kg)": 85,
  "Position": "Forward",
  "Bench Press (kg)": 125,
  "Squat (kg)": 160,
  "Sprint Time (sec)": 4.52,
  "Vertical Jump (cm)": 88,
  "Max Running Distance (km)": 12.5,
  "Awards": "Player of the Month (Oct 2023)",
  "Image": "https://images.unsplash.com/photo-1500648767791-00dcc994a43e?w=500"
}
```
**Audit Deficiencies:**
- PascalCase and spaced property names (`"Height (cm)"`, `"Bench Press (kg)"`) require brittle mapping code across components.
- Completely disconnected from live Firestore database records.
- Obscures the fact that real recruiters cannot see real registered athletes in the current application.

---

## 4. Target Relational Architecture (PostgreSQL)

To transform this system into a robust platform, all unstructured and static documents must be migrated to a normalized PostgreSQL relational schema:

```
Target PostgreSQL Schemas:
├── Identity & RBAC:
│   ├── users (UUID PK, email UNIQUE, password_hash, is_active, is_verified)
│   ├── roles (id, name: 'athlete'|'recruiter'|'admin', description)
│   ├── user_roles (user_id FK, role_id FK)
│   └── refresh_sessions (id, user_id FK, token_hash, expires_at, revoked_at)
├── Profiles:
│   ├── athlete_profiles (user_id FK, sport, position, height_cm, weight_kg, country, city, bio)
│   └── recruiter_profiles (user_id FK, organization, designation, verification_status)
├── Access Control & Consent (Critical):
│   └── athlete_recruiter_access (id, athlete_id FK, recruiter_id FK, status: 'requested'|'approved'|'revoked', consent_expires_at)
├── Telemetry & Performance (Time-Series):
│   ├── health_telemetry (id, athlete_id FK, recorded_at, heart_rate, hrv, sleep_minutes, stress_score)
│   └── physical_assessments (id, athlete_id FK, test_date, sprint_40m, vertical_jump_cm, bench_press_kg)
└── Audit:
    └── audit_logs (id, actor_user_id FK, action, resource_type, resource_id, metadata JSONB, ip_address)
```
