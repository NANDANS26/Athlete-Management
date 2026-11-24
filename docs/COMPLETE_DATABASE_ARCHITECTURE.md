# Complete PostgreSQL Data Architecture & Database Specification

## 1. Executive Summary & Engine Baseline

The Athlete Management Platform is persisted exclusively by **PostgreSQL 18.1** running locally without container orchestration or Docker abstraction. The database schema encompasses **48 tables** engineered to 3NF standards, enforcing strict referential integrity, check constraints, composite unique keys, and targeted performance indexes.

- **DBMS**: PostgreSQL 18.1 (x86_64, Windows Local Installation)
- **Driver**: `psycopg2-binary` (Synchronous SQLAlchemy 2.0 ORM Engine)
- **Connection Pool**: `QueuePool` (Default pool_size=10, max_overflow=20, pool_pre_ping=True)
- **Target Databases**: `athlete_mgmt` (Production/Development), `athlete_mgmt_test` (Automated Pytest Isolation)
- **Primary Schema**: `public`
- **Total Tables**: 48 across 9 distinct functional domains

---

## 2. Table Catalog by Subsystem

### Subsystem 1: Core Identity, Security & Access Control (6 Tables)
1. **`users`**: Master user authentication entity.
   - `id` (UUID, PK, default `gen_random_uuid()`)
   - `email` (VARCHAR(255), UNIQUE, NOT NULL, INDEX)
   - `password_hash` (VARCHAR(255), NOT NULL, Argon2id)
   - `full_name` (VARCHAR(150), NOT NULL)
   - `is_active` (BOOLEAN, default TRUE)
   - `is_verified` (BOOLEAN, default FALSE)
   - `created_at` (TIMESTAMPTZ, default `now()`)
   - `updated_at` (TIMESTAMPTZ, default `now()`)

2. **`roles`**: System permission roles (`athlete`, `recruiter`, `coach`, `admin`).
   - `id` (INT, PK, auto-increment)
   - `name` (VARCHAR(50), UNIQUE, NOT NULL)
   - `description` (TEXT)

3. **`user_roles`**: Many-to-many user-to-role mappings.
   - `id` (INT, PK, auto-increment)
   - `user_id` (UUID, FK -> `users.id`, ON DELETE CASCADE, INDEX)
   - `role_id` (INT, FK -> `roles.id`, ON DELETE RESTRICT, INDEX)
   - `assigned_at` (TIMESTAMPTZ, default `now()`)

4. **`refresh_sessions`**: Server-side rotated refresh token tracking.
   - `id` (UUID, PK)
   - `user_id` (UUID, FK -> `users.id`, ON DELETE CASCADE, INDEX)
   - `token_hash` (VARCHAR(64), NOT NULL, INDEX) - SHA-256 digest of refresh token
   - `is_revoked` (BOOLEAN, default FALSE)
   - `expires_at` (TIMESTAMPTZ, NOT NULL)
   - `created_at` (TIMESTAMPTZ, default `now()`)

5. **`audit_logs`**: System activity and compliance auditing.
   - `id` (UUID, PK)
   - `user_id` (UUID, FK -> `users.id`, NULL on system events)
   - `action` (VARCHAR(100), NOT NULL, INDEX)
   - `entity` (VARCHAR(100), NOT NULL)
   - `entity_id` (VARCHAR(100))
   - `ip_address` (VARCHAR(45))
   - `details` (JSONB)
   - `created_at` (TIMESTAMPTZ, default `now()`, INDEX)

6. **`user_preferences`**: User-specific configuration and telemetry preferences.
   - `user_id` (UUID, PK, FK -> `users.id`, ON DELETE CASCADE)
   - `dark_mode` (BOOLEAN, default TRUE)
   - `email_notifications` (BOOLEAN, default TRUE)
   - `push_notifications` (BOOLEAN, default TRUE)
   - `measurement_system` (VARCHAR(10), default 'metric')

---

### Subsystem 2: Profiles & Athletic Demographics (3 Tables)
7. **`athlete_profiles`**: Comprehensive athletic identity and baseline demographics.
   - `id` (UUID, PK)
   - `user_id` (UUID, UNIQUE, FK -> `users.id`, ON DELETE CASCADE)
   - `sport_id` (INT, FK -> `sports.id`)
   - `position_id` (INT, FK -> `positions.id`)
   - `gender` (VARCHAR(20))
   - `birth_date` (DATE)
   - `height_cm` (NUMERIC(5,2))
   - `weight_kg` (NUMERIC(5,2))
   - `body_fat_pct` (NUMERIC(4,2))
   - `muscle_mass_pct` (NUMERIC(4,2))
   - `resting_heart_rate` (INT)
   - `sleep_hours` (NUMERIC(3,1))
   - `country` (VARCHAR(100))
   - `city` (VARCHAR(100))
   - `profile_image_url` (VARCHAR(500))
   - `bio` (TEXT)
   - `fitness_level` (VARCHAR(50))
   - `experience_years` (INT)
   - `preferred_training_time` (VARCHAR(20))
   - `schedule_set` (BOOLEAN, default FALSE)
   - `onboarding_completed` (BOOLEAN, default FALSE)
   - `verification_status` (VARCHAR(30), default 'pending')

8. **`recruiter_profiles`**: Talent scout and recruitment agency identity.
   - `id` (UUID, PK)
   - `user_id` (UUID, UNIQUE, FK -> `users.id`, ON DELETE CASCADE)
   - `organization` (VARCHAR(150), NOT NULL)
   - `recruiter_type` (VARCHAR(50), NOT NULL)
   - `sport_specialization` (VARCHAR(100))
   - `badge` (VARCHAR(50), default 'Verified Scout')
   - `verification_status` (VARCHAR(30), default 'pending')
   - `active_athletes_scouted` (INT, default 0)

9. **`athlete_achievements`**: Verified sports accolades, competition medals, and records.
   - `id` (UUID, PK)
   - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
   - `title` (VARCHAR(200), NOT NULL)
   - `description` (TEXT)
   - `category` (VARCHAR(50))
   - `awarded_date` (DATE, NOT NULL)
   - `verification_document_url` (VARCHAR(500))

---

### Subsystem 3: Sports Taxonomy & Benchmark Catalog (4 Tables)
10. **`sports`**: Master sports catalog (e.g. Football, Basketball, Athletics, Swimming).
    - `id` (INT, PK, auto-increment)
    - `name` (VARCHAR(100), UNIQUE, NOT NULL)
    - `category` (VARCHAR(50))
    - `description` (TEXT)

11. **`positions`**: Sport-specific positional assignments.
    - `id` (INT, PK, auto-increment)
    - `sport_id` (INT, FK -> `sports.id`, ON DELETE CASCADE, INDEX)
    - `name` (VARCHAR(100), NOT NULL)
    - `code` (VARCHAR(20), NOT NULL)

12. **`performance_test_definitions`**: Standardized testing protocols.
    - `id` (INT, PK, auto-increment)
    - `sport_id` (INT, FK -> `sports.id`, ON DELETE CASCADE, INDEX)
    - `name` (VARCHAR(150), NOT NULL)
    - `metric_unit` (VARCHAR(30), NOT NULL)
    - `higher_is_better` (BOOLEAN, default TRUE)
    - `standard_protocol` (TEXT)

13. **`exercise_library`**: Taxonomy of training exercises and target muscle groups.
    - `id` (INT, PK, auto-increment)
    - `name` (VARCHAR(150), UNIQUE, NOT NULL)
    - `category` (VARCHAR(50), NOT NULL)
    - `target_muscle_group` (VARCHAR(100))
    - `equipment_required` (VARCHAR(100))

---

### Subsystem 4: Performance Tracking & Diagnostics (5 Tables)
14. **`performance_records`**: Empirical athletic assessment records.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `test_id` (INT, FK -> `performance_test_definitions.id`, NULLABLE)
    - `test_name` (VARCHAR(150), NOT NULL)
    - `metric_value` (DOUBLE PRECISION, NOT NULL)
    - `unit` (VARCHAR(30), NOT NULL)
    - `test_date` (TIMESTAMPTZ, NOT NULL, INDEX)
    - `source` (VARCHAR(50), default 'manual')
    - `verified` (BOOLEAN, default FALSE)
    - `notes` (TEXT)

15. **`performance_targets`**: Athlete performance milestones and KPI goals.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE)
    - `metric_name` (VARCHAR(100), NOT NULL)
    - `target_value` (DOUBLE PRECISION, NOT NULL)
    - `target_date` (DATE)
    - `achieved` (BOOLEAN, default FALSE)

16. **`body_composition_logs`**: Anthropometric and body composition timeline.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `recorded_date` (DATE, NOT NULL)
    - `weight_kg` (NUMERIC(5,2))
    - `body_fat_pct` (NUMERIC(4,2))
    - `muscle_mass_pct` (NUMERIC(4,2))
    - `bmi` (NUMERIC(4,2))

17. **`combine_events`**: Structured combine / trial events.
    - `id` (UUID, PK)
    - `name` (VARCHAR(200), NOT NULL)
    - `organizer` (VARCHAR(150))
    - `event_date` (DATE, NOT NULL)
    - `location` (VARCHAR(200))

18. **`combine_results`**: Athlete performance scores within combine events.
    - `id` (UUID, PK)
    - `combine_id` (UUID, FK -> `combine_events.id`, ON DELETE CASCADE)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE)
    - `overall_score` (DOUBLE PRECISION)
    - `ranking` (INT)

---

### Subsystem 5: Training & Periodization (5 Tables)
19. **`training_plans`**: Periodized training microcycles and mesocycles.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `title` (VARCHAR(200), NOT NULL)
    - `goal` (VARCHAR(100))
    - `start_date` (DATE, NOT NULL)
    - `end_date` (DATE)
    - `status` (VARCHAR(30), default 'active')

20. **`training_sessions`**: Scheduled workout sessions.
    - `id` (UUID, PK)
    - `plan_id` (UUID, FK -> `training_plans.id`, ON DELETE CASCADE, INDEX)
    - `session_name` (VARCHAR(150), NOT NULL)
    - `session_type` (VARCHAR(50), NOT NULL)
    - `scheduled_at` (TIMESTAMPTZ, NOT NULL)
    - `duration_minutes` (INT, default 60)
    - `intensity` (VARCHAR(20), default 'medium')
    - `status` (VARCHAR(30), default 'scheduled')

21. **`workout_exercises`**: Exercises mapped into training sessions.
    - `id` (UUID, PK)
    - `session_id` (UUID, FK -> `training_sessions.id`, ON DELETE CASCADE, INDEX)
    - `exercise_id` (INT, FK -> `exercise_library.id`)
    - `order_index` (INT, default 1)
    - `sets` (INT, default 3)
    - `reps` (VARCHAR(30), default '10')
    - `weight_kg` (NUMERIC(6,2))
    - `rest_seconds` (INT, default 90)

22. **`session_completion_logs`**: Empirical completion logs with Foster session RPE calculation.
    - `id` (UUID, PK)
    - `session_id` (UUID, UNIQUE, FK -> `training_sessions.id`, ON DELETE CASCADE)
    - `completed_at` (TIMESTAMPTZ, default `now()`)
    - `actual_duration_minutes` (INT, NOT NULL)
    - `rpe_score` (INT, CHECK 1-10)
    - `session_load` (DOUBLE PRECISION) - Foster Score (`duration * rpe`)
    - `notes` (TEXT)

23. **`training_feedbacks`**: Post-session subjective feedback from athlete or coach.
    - `id` (UUID, PK)
    - `session_id` (UUID, FK -> `training_sessions.id`, ON DELETE CASCADE)
    - `author_id` (UUID, FK -> `users.id`)
    - `feedback_text` (TEXT, NOT NULL)
    - `created_at` (TIMESTAMPTZ, default `now()`)

---

### Subsystem 6: Nutrition & Hydration (5 Tables)
24. **`meals`**: Logged meals and consumed dishes.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `food_name` (VARCHAR(200), NOT NULL)
    - `meal_type` (VARCHAR(50), NOT NULL)
    - `meal_date` (TIMESTAMPTZ, NOT NULL, INDEX)
    - `calories` (INT, default 0)
    - `protein_g` (DOUBLE PRECISION, default 0)
    - `carbs_g` (DOUBLE PRECISION, default 0)
    - `fats_g` (DOUBLE PRECISION, default 0)
    - `serving_size` (VARCHAR(50))

25. **`nutrition_plans`**: Prescribed macronutrient meal plans.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE)
    - `title` (VARCHAR(150), NOT NULL)
    - `daily_calorie_target` (INT, NOT NULL)
    - `protein_target_g` (DOUBLE PRECISION)
    - `carbs_target_g` (DOUBLE PRECISION)
    - `fats_target_g` (DOUBLE PRECISION)
    - `is_active` (BOOLEAN, default TRUE)

26. **`hydration_logs`**: Fluid consumption logs throughout daily hydration windows.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `recorded_at` (TIMESTAMPTZ, default `now()`)
    - `volume_ml` (INT, NOT NULL)

27. **`supplement_logs`**: Athletic supplements taken.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE)
    - `supplement_name` (VARCHAR(150), NOT NULL)
    - `dosage` (VARCHAR(50))
    - `taken_at` (TIMESTAMPTZ, default `now()`)

28. **`daily_macro_summaries`**: Aggregated daily calorie and macronutrient totals.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `summary_date` (DATE, NOT NULL)
    - `total_calories` (INT)
    - `total_protein_g` (DOUBLE PRECISION)
    - `total_carbs_g` (DOUBLE PRECISION)
    - `total_fats_g` (DOUBLE PRECISION)
    - `water_total_ml` (INT)
    - UNIQUE (`athlete_id`, `summary_date`)

---

### Subsystem 7: Health, Recovery & Wearables (5 Tables)
29. **`physiological_metrics`**: Wearable and biometric timeseries data.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `recorded_at` (TIMESTAMPTZ, NOT NULL, INDEX)
    - `heart_rate_bpm` (INT)
    - `resting_heart_rate_bpm` (INT)
    - `hrv_rmssd` (DOUBLE PRECISION)
    - `sleep_hours` (DOUBLE PRECISION)
    - `sleep_deep_hours` (DOUBLE PRECISION)
    - `respiratory_rate` (DOUBLE PRECISION)
    - `spo2_pct` (DOUBLE PRECISION)
    - `steps_count` (INT)
    - `active_calories_burned` (INT)

30. **`recovery_records`**: Calibrated algorithmic recovery scores and fatigue indices.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `recorded_at` (TIMESTAMPTZ, NOT NULL, INDEX)
    - `recovery_score` (DOUBLE PRECISION, NOT NULL) - 0-100 scale
    - `fatigue_level` (DOUBLE PRECISION) - 0-100 scale
    - `sleep_quality_pct` (DOUBLE PRECISION)
    - `resting_hr` (INT)
    - `notes` (TEXT)

31. **`wearable_devices`**: Device hardware metadata and vendor catalog.
    - `id` (INT, PK, auto-increment)
    - `name` (VARCHAR(100), NOT NULL)
    - `brand` (VARCHAR(50), NOT NULL)
    - `connection_protocol` (VARCHAR(50), NOT NULL) - 'oauth2', 'bluetooth', 'cloud_api'

32. **`wearable_connections`**: Athlete-to-device active connection status and tokens.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `device_id` (INT, FK -> `wearable_devices.id`)
    - `device_type` (VARCHAR(50), NOT NULL)
    - `is_connected` (BOOLEAN, default TRUE)
    - `last_sync_at` (TIMESTAMPTZ)
    - `battery_level_pct` (INT)
    - `auth_token_encrypted` (TEXT)

33. **`injury_records`**: Clinical injury history and recovery progress.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `body_part` (VARCHAR(100), NOT NULL)
    - `diagnosis` (VARCHAR(200), NOT NULL)
    - `severity` (VARCHAR(30), NOT NULL) - 'low', 'moderate', 'high', 'critical'
    - `injured_at` (DATE, NOT NULL)
    - `expected_return_date` (DATE)
    - `status` (VARCHAR(30), default 'active') - 'active', 'rehabilitating', 'cleared'
    - `cleared_by` (VARCHAR(150))

---

### Subsystem 8: Scouting, Recruiter Operations & Contracts (6 Tables)
34. **`recruiter_shortlists`**: Recruiter saved athlete candidate folders.
    - `id` (UUID, PK)
    - `recruiter_id` (UUID, FK -> `recruiter_profiles.id`, ON DELETE CASCADE, INDEX)
    - `name` (VARCHAR(150), NOT NULL)
    - `sport_category` (VARCHAR(50))
    - `created_at` (TIMESTAMPTZ, default `now()`)

35. **`shortlist_items`**: Athletes added to specific recruiter shortlists.
    - `id` (UUID, PK)
    - `shortlist_id` (UUID, FK -> `recruiter_shortlists.id`, ON DELETE CASCADE, INDEX)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `evaluation_notes` (TEXT)
    - `rating` (INT, CHECK 1-5)
    - `added_at` (TIMESTAMPTZ, default `now()`)
    - UNIQUE (`shortlist_id`, `athlete_id`)

36. **`recruiter_consents`**: Explicit athlete consent grants for private data viewing.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `recruiter_id` (UUID, FK -> `recruiter_profiles.id`, ON DELETE CASCADE, INDEX)
    - `scope` (VARCHAR(50), NOT NULL) - 'performance_only', 'full_metrics', 'contract_direct'
    - `is_granted` (BOOLEAN, default TRUE)
    - `granted_at` (TIMESTAMPTZ, default `now()`)
    - `expires_at` (TIMESTAMPTZ)
    - `revoked_at` (TIMESTAMPTZ)

37. **`recruitment_inquiries`**: Direct inquiries and communications from recruiters to athletes.
    - `id` (UUID, PK)
    - `recruiter_id` (UUID, FK -> `recruiter_profiles.id`, ON DELETE CASCADE)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE)
    - `subject` (VARCHAR(200), NOT NULL)
    - `message` (TEXT, NOT NULL)
    - `status` (VARCHAR(30), default 'sent') - 'sent', 'viewed', 'accepted', 'declined'
    - `sent_at` (TIMESTAMPTZ, default `now()`)

38. **`athlete_contracts`**: Formal contracts, agreements, and trial terms.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `recruiter_id` (UUID, FK -> `recruiter_profiles.id`, ON DELETE SET NULL)
    - `title` (VARCHAR(200), NOT NULL)
    - `organization` (VARCHAR(150), NOT NULL)
    - `status` (VARCHAR(50), default 'draft') - 'draft', 'offer_sent', 'negotiating', 'signed', 'terminated'
    - `salary_amount` (NUMERIC(12,2))
    - `currency` (VARCHAR(10), default 'USD')
    - `start_date` (DATE, NOT NULL)
    - `end_date` (DATE)
    - `contract_document_url` (VARCHAR(500))

39. **`contract_events`**: Audit and milestone events across the contract lifecycle.
    - `id` (UUID, PK)
    - `contract_id` (UUID, FK -> `athlete_contracts.id`, ON DELETE CASCADE, INDEX)
    - `event_type` (VARCHAR(50), NOT NULL)
    - `actor_id` (UUID, FK -> `users.id`)
    - `notes` (TEXT)
    - `created_at` (TIMESTAMPTZ, default `now()`)

---

### Subsystem 9: Notifications, Community & Machine Learning (9 Tables)
40. **`notifications`**: In-app push and user notifications.
    - `id` (UUID, PK)
    - `user_id` (UUID, FK -> `users.id`, ON DELETE CASCADE, INDEX)
    - `title` (VARCHAR(200), NOT NULL)
    - `message` (TEXT, NOT NULL)
    - `category` (VARCHAR(50), NOT NULL) - 'system', 'recruiter', 'performance', 'ai'
    - `is_read` (BOOLEAN, default FALSE, INDEX)
    - `action_url` (VARCHAR(255))
    - `created_at` (TIMESTAMPTZ, default `now()`)

41. **`community_posts`**: Social discussions and athlete trial announcements.
    - `id` (UUID, PK)
    - `author_id` (UUID, FK -> `users.id`, ON DELETE CASCADE, INDEX)
    - `title` (VARCHAR(200))
    - `content` (TEXT, NOT NULL)
    - `sport` (VARCHAR(100))
    - `media_url` (VARCHAR(500))
    - `likes_count` (INT, default 0)
    - `comments_count` (INT, default 0)
    - `created_at` (TIMESTAMPTZ, default `now()`, INDEX)

42. **`community_comments`**: Threaded replies to community posts.
    - `id` (UUID, PK)
    - `post_id` (UUID, FK -> `community_posts.id`, ON DELETE CASCADE, INDEX)
    - `author_id` (UUID, FK -> `users.id`, ON DELETE CASCADE)
    - `content` (TEXT, NOT NULL)
    - `created_at` (TIMESTAMPTZ, default `now()`)

43. **`community_post_votes`**: Likes and upvotes on community posts.
    - `id` (UUID, PK)
    - `post_id` (UUID, FK -> `community_posts.id`, ON DELETE CASCADE)
    - `user_id` (UUID, FK -> `users.id`, ON DELETE CASCADE)
    - `vote_direction` (VARCHAR(10), default 'up')
    - UNIQUE (`post_id`, `user_id`)

44. **`ml_models`**: Machine learning model registry.
    - `id` (UUID, PK)
    - `name` (VARCHAR(100), UNIQUE, NOT NULL) - e.g. 'injury_risk_screener', 'fatigue_forecaster'
    - `task_type` (VARCHAR(50), NOT NULL) - 'classification', 'regression', 'clustering'
    - `description` (TEXT)

45. **`ml_model_versions`**: Deployed version weights, hyperparameters, and artifacts.
    - `id` (UUID, PK)
    - `model_id` (UUID, FK -> `ml_models.id`, ON DELETE CASCADE)
    - `version_tag` (VARCHAR(50), NOT NULL)
    - `artifact_path` (VARCHAR(500), NOT NULL)
    - `is_current_production` (BOOLEAN, default FALSE)
    - `registered_at` (TIMESTAMPTZ, default `now()`)

46. **`ml_predictions`**: Server-side machine learning inference predictions.
    - `id` (UUID, PK)
    - `model_version_id` (UUID, FK -> `ml_model_versions.id`, ON DELETE SET NULL)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `prediction_type` (VARCHAR(50), NOT NULL)
    - `prediction_value` (JSONB, NOT NULL)
    - `confidence_score` (DOUBLE PRECISION)
    - `generated_at` (TIMESTAMPTZ, default `now()`)

47. **`ml_recommendations`**: Explainable AI prescription recommendations.
    - `id` (UUID, PK)
    - `athlete_id` (UUID, FK -> `athlete_profiles.id`, ON DELETE CASCADE, INDEX)
    - `category` (VARCHAR(50), NOT NULL)
    - `recommendation_text` (TEXT, NOT NULL)
    - `is_actioned` (BOOLEAN, default FALSE)
    - `created_at` (TIMESTAMPTZ, default `now()`)

48. **`ml_explainability_records`**: Feature attributions (SHAP values) for explainable AI.
    - `id` (UUID, PK)
    - `prediction_id` (UUID, FK -> `ml_predictions.id`, ON DELETE CASCADE)
    - `feature_name` (VARCHAR(100), NOT NULL)
    - `attribution_value` (DOUBLE PRECISION, NOT NULL)
