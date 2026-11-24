# Complete Database Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ user_roles : has
    roles ||--o{ user_roles : assigned_to
    users ||--o{ refresh_sessions : establishes
    users ||--o{ audit_logs : generates
    users ||--o| user_preferences : configures
    users ||--o| athlete_profiles : owns
    users ||--o| recruiter_profiles : owns
    users ||--o{ notifications : receives
    users ||--o{ community_posts : authors
    users ||--o{ community_comments : writes
    users ||--o{ community_post_votes : casts

    sports ||--o{ positions : categorizes
    sports ||--o{ performance_test_definitions : establishes
    sports ||--o{ athlete_profiles : specialized_in
    positions ||--o{ athlete_profiles : plays_at

    athlete_profiles ||--o{ athlete_achievements : earns
    athlete_profiles ||--o{ performance_records : achieves
    athlete_profiles ||--o{ performance_targets : sets
    athlete_profiles ||--o{ body_composition_logs : tracks
    athlete_profiles ||--o{ combine_results : participates
    combine_events ||--o{ combine_results : records

    athlete_profiles ||--o{ training_plans : executes
    training_plans ||--o{ training_sessions : contains
    exercise_library ||--o{ workout_exercises : details
    training_sessions ||--o{ workout_exercises : schedules
    training_sessions ||--o| session_completion_logs : completes
    training_sessions ||--o{ training_feedbacks : receives

    athlete_profiles ||--o{ meals : logs
    athlete_profiles ||--o{ nutrition_plans : follows
    athlete_profiles ||--o{ hydration_logs : records
    athlete_profiles ||--o{ supplement_logs : consumes
    athlete_profiles ||--o{ daily_macro_summaries : summarizes

    athlete_profiles ||--o{ physiological_metrics : collects
    athlete_profiles ||--o{ recovery_records : calculates
    wearable_devices ||--o{ wearable_connections : interfaces
    athlete_profiles ||--o{ wearable_connections : connects
    athlete_profiles ||--o{ injury_records : incurs

    recruiter_profiles ||--o{ recruiter_shortlists : manages
    recruiter_shortlists ||--o{ shortlist_items : groups
    athlete_profiles ||--o{ shortlist_items : listed_in

    athlete_profiles ||--o{ recruiter_consents : grants
    recruiter_profiles ||--o{ recruiter_consents : receives_access

    recruiter_profiles ||--o{ recruitment_inquiries : initiates
    athlete_profiles ||--o{ recruitment_inquiries : targeted_by

    athlete_profiles ||--o{ athlete_contracts : bound_by
    recruiter_profiles ||--o{ athlete_contracts : offers
    athlete_contracts ||--o{ contract_events : logs_events

    community_posts ||--o{ community_comments : receives
    community_posts ||--o{ community_post_votes : tallied_in

    ml_models ||--o{ ml_model_versions : publishes
    ml_model_versions ||--o{ ml_predictions : infers
    athlete_profiles ||--o{ ml_predictions : targets
    ml_predictions ||--o{ ml_explainability_records : explains
    athlete_profiles ||--o{ ml_recommendations : guides
```

## Relationship Rules & Integrity Matrix

1. **Cascade Deletes**:
   - `users -> athlete_profiles`: If a user account is deleted, their athletic profile, training history, nutrition, recovery, and achievements are cascaded in strict compliance with GDPR right-to-be-forgotten.
   - `athlete_profiles -> performance_records, training_plans, meals, physiological_metrics, recovery_records`: Core timeseries data are children of the profile entity.
   - `training_sessions -> session_completion_logs, workout_exercises`: Training composition cascades cleanly.

2. **Restrict Deletes & Preservation**:
   - `roles -> user_roles`: Roles cannot be deleted while assigned to active users.
   - `sports -> positions`: Sports cannot be dropped if athlete profiles or test definitions reference them.
   - `athlete_contracts -> recruiter_profiles`: If a recruiter user is removed, historical signed contracts retain `recruiter_id = SET NULL` to preserve athletic legal agreements.

3. **Consent & Privacy Constraints**:
   - `recruiter_consents`: Implements explicit foreign keys to both `athlete_profiles.id` and `recruiter_profiles.id`. Queries from recruiters must verify `is_granted = TRUE` and `expires_at > now()` before returning unscoped health, injury, or telemetry rows.
