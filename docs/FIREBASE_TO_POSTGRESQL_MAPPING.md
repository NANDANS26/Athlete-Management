# Firebase to PostgreSQL Mapping Matrix

## 1. Architectural Transition Overview

The legacy application utilized Firebase Authentication for user accounts, Firestore / Realtime Database for document persistence, and client-side SDK listeners for state updates.

All persistence has been migrated to local **PostgreSQL 18.1** with FastAPI serving RESTful endpoints and type-safe data access layers.

---

## 2. Comprehensive Entity Mapping Matrix

| Legacy Firebase Construct | Type | PostgreSQL Target Table(s) | Type / Column Mapping | Notes & Normalization |
| :--- | :--- | :--- | :--- | :--- |
| `firebase.auth().currentUser` | Auth Object | `users`, `roles`, `user_roles`, `refresh_sessions` | `uid` -> `users.id` (UUID)<br>`email` -> `users.email`<br>`displayName` -> `users.full_name` | Firebase client auth completely eliminated. Replaced with Argon2id password hashing and JWT access/refresh token rotation. |
| `athletes/{uid}` | Document | `athlete_profiles` | `height` -> `height_cm`<br>`weight` -> `weight_kg`<br>`bodyFat` -> `body_fat_pct`<br>`muscleMass` -> `muscle_mass_pct`<br>`sport` -> `sports.name` | Normalized denormalized JSON fields into typed scalar columns. Relational lookup to `sports` catalog. |
| `recruiters/{uid}` | Document | `recruiter_profiles` | `organization` -> `organization`<br>`recruiterType` -> `recruiter_type`<br>`sportSpecialization` -> `sport_specialization` | Strict role isolation; recruiters cannot hold athlete profiles simultaneously. |
| `performance/{uid}/records` | Subcollection | `performance_records` | `testName` -> `test_name`<br>`value` -> `metric_value`<br>`unit` -> `unit`<br>`timestamp` -> `test_date` | Converted client-side timestamps to `TIMESTAMPTZ`. Optional relational link to `performance_test_definitions`. |
| `training/{uid}/plans` | Document / Array | `training_plans`, `training_sessions`, `workout_exercises` | `planName` -> `training_plans.title`<br>`days[].workouts` -> `training_sessions`<br>`exercises[]` -> `workout_exercises` | Flattened deeply nested JSON documents into 3NF normalized tables. |
| `health/metrics/{uid}` | Realtime DB | `physiological_metrics`, `recovery_records` | `heartRate` -> `heart_rate_bpm`<br>`sleep` -> `sleep_hours`<br>`steps` -> `steps_count`<br>`recoveryScore` -> `recovery_score` | Removed 5-second `Math.random()` simulation loops. Real recovery scores computed from logged training load and sleep telemetry. |
| `nutrition/{uid}/meals` | Subcollection | `meals`, `daily_macro_summaries` | `foodName` -> `food_name`<br>`calories` -> `calories`<br>`protein` -> `protein_g`<br>`carbs` -> `carbs_g`<br>`fats` -> `fats_g` | Relational meal persistence with automatic daily macro aggregations. |
| `community/posts` | Collection | `community_posts`, `community_comments`, `community_post_votes` | `authorId` -> `author_id`<br>`content` -> `content`<br>`likes` -> `likes_count`<br>`timestamp` -> `created_at` | Fully relational discussion forum with individual vote deduplication. |
| `wearables/{uid}` | Document | `wearable_connections`, `wearable_devices` | `deviceType` -> `device_type`<br>`connected` -> `is_connected`<br>`lastSync` -> `last_sync_at` | Removed client secret exposure from Vite environment variables. Secure backend OAuth flows. |

---

## 3. Behavioral Differences & Data Integrity Improvements

1. **Strict Type Safety**:
   - In Firestore, fields could freely alternate between string, number, or undefined. PostgreSQL enforces strict column types (`NUMERIC(5,2)`, `INT`, `TIMESTAMPTZ`, `BOOLEAN`).
2. **Referential Integrity**:
   - In Firebase, orphaned documents frequently occurred when a user was removed from Firebase Auth while Firestore documents persisted. PostgreSQL foreign key constraints (`ON DELETE CASCADE`) guarantee zero dangling child rows.
3. **Data Protection & Privacy**:
   - In Firestore, security rules were often permissive (`allow read, write: if request.auth != null`). In PostgreSQL, athlete health records are isolated behind role checks and consent token validations.
