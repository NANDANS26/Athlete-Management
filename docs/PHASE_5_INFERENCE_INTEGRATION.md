# PHASE 5: INFERENCE SERVICE & API INTEGRATION ARCHITECTURE

**Document ID:** `PHASE_5_INFERENCE_INTEGRATION`  
**Service Class:** `InferenceService` (`backend/ml/inference/service.py`)  
**Router Prefix:** `/api/v1/ai` (`backend/app/api/v1/endpoints/ai.py`)  

---

## 1. Inference Pipeline Architecture

```
Client (Athlete / Recruiter)
            │
            ▼
[POST /api/v1/ai/predict]
            │
            ├─► check_athlete_access(athlete_id, current_user, db)  (Rule 7 Consent)
            │
            ▼
[InferenceService.predict()]
            │
            ├─► extract_features_for_athlete()
            │       ├─► Queries athlete profile biometrics
            │       ├─► Queries historical performance_records
            │       └─► If < 2 trials: Returns status="insufficient_data" (Honest State)
            │
            ├─► FeaturePipeline.transform_records() & prepare_xy()
            │
            ├─► Champion Model Predict (GradientBoostingRegressor)
            │
            ├─► AthleticExplainabilityEngine (90% CI + Top Feature Drivers + Summary)
            │
            ├─► Insert into ml_predictions table (Audit log)
            │
            ▼
JSON Response with Predicted Value, CI, Explanation, and Model Metadata
```

---

## 2. API Endpoints Specification

### 2.1 `GET /api/v1/ai/models`
- **Description:** Returns all registered models, task types, descriptions, active versions, and evaluation metrics.
- **Authorization:** Authenticated user (Athlete, Recruiter, Admin).

### 2.2 `POST /api/v1/ai/predict`
- **Description:** Executes personalized machine learning trajectory forecasting.
- **Request Body:**
  ```json
  {
    "athlete_id": "c7631416-6c0c-4f89-803b-06a1127c8dca",
    "metric_code": "SPRINT_40YD",
    "custom_input": null
  }
  ```
- **Authorization & Consent:**
  - Athletes can predict for their own profile.
  - Recruiters require active approved recruiter consent (status="approved", scope in "full" or "performance"). Returns 403 Forbidden otherwise.
- **Response (Sufficient Data):**
  ```json
  {
    "status": "success",
    "athlete_id": "c7631416-6c0c-4f89-803b-06a1127c8dca",
    "metric_code": "SPRINT_40YD",
    "is_prediction_available": true,
    "predicted_value": 4.46,
    "unit": "s",
    "confidence_interval": [4.43, 4.49],
    "confidence_score": 0.94,
    "model_version": "v1.0.0",
    "model_name": "SprintTrajectoryForecaster",
    "explanation": {
      "confidence_interval_90": [4.43, 4.49],
      "top_drivers": [
        {"feature": "prior_metric_value", "importance": 0.814, "value": 4.48},
        {"feature": "historical_best_metric", "importance": 0.092, "value": 4.48}
      ],
      "human_readable_summary": "Forecasted next performance: 4.46s (90% CI: [4.43s, 4.49s]). Most recent trial baseline (4.48s) accounts for primary momentum."
    }
  }
  ```
- **Response (Insufficient Data):**
  ```json
  {
    "status": "insufficient_data",
    "is_prediction_available": false,
    "predicted_value": null,
    "message": "Insufficient longitudinal observations: Athlete has < 2 recorded trials.",
    "required_action": "Log at least 2 verified performance trials for this metric to unlock ML forecasting."
  }
  ```

### 2.3 `GET /api/v1/ai/insights`
- **Description:** Returns athlete's complete AI insights payload including active ML forecast, recovery score, injury risk heuristics, and recommendations.

### 2.4 `GET /api/v1/ai/readiness/{athlete_id}`
- **Description:** Returns training readiness status based on logged recovery metrics with consent check.
