# PHASE 5.1.2 — RUNTIME INFERENCE AUDIT REPORT

## 1. Executive Summary

This forensic runtime audit traces the complete execution path of the **SprintTrajectoryForecaster** inference pipeline within the Athlete Management platform. The audit verifies that model prediction, feature extraction, task-specific dual-path dispatching, conformal prediction interval generation, database audit logging, and frontend rendering strictly adhere to privacy, security, statistical rigor, and architectural isolation rules.

---

## 2. End-to-End Runtime Inference Path

```mermaid
sequenceDiagram
    autonumber
    actor User as Athlete / Recruiter
    participant Frontend as React Frontend (AIInsights.tsx)
    participant API as FastAPI Router (/api/v1/ai/predict)
    participant Security as Auth & RBAC (check_athlete_access)
    participant Service as InferenceService (service.py)
    participant Pipeline as FeaturePipeline (pipeline.py)
    participant Model as GB Model / Persistence Engine
    participant Explainer as AthleticExplainabilityEngine
    participant DB as PostgreSQL (ml_predictions)

    User->>Frontend: Load Athlete Insights / Request Forecast
    Frontend->>API: POST /api/v1/ai/predict {athlete_id, metric_code}
    API->>Security: Validate JWT & Verify Ownership / Consent
    Security-->>API: Authorized (200 OK)
    API->>Service: predict(athlete_id, target_metric_code, custom_input)
    Service->>DB: Query AthleteProfile biometrics & verified marks
    Service->>Pipeline: transform_records(df_input) (Zero Target Leakage)
    alt k = 1 (Cold Start)
        Service->>Model: GradientBoostingRegressor.predict(X)
        Service->>Explainer: generate_explanation(k1_margin = +/- 0.1635s)
    else k >= 2 (Repeat Trial)
        Service->>Model: Persistence Baseline (prior_metric_value)
        Service->>Explainer: generate_explanation(ksub_margin = +/- 0.0300s)
    end
    Service->>DB: INSERT INTO ml_predictions (audit record)
    Note over Service,DB: NEVER touches performance_records or performance_metrics
    Service-->>API: PredictionResponse (stratified bounds, calibration metadata)
    API-->>Frontend: JSON payload with experimental disclaimers
    Frontend-->>User: Render Trajectory Card with clear statistical bounds
```

---

## 3. Step-by-Step Code Verification

### 3.1 Authentication and Access Control
- **File**: `backend/app/api/v1/endpoints/ai.py` (`run_model_prediction`)
- **Verification**:
  - Requires valid JWT bearer token via `Depends(get_current_user)`.
  - Enforces `check_athlete_access(req.athlete_id, current_user, db)`.
  - If caller is athlete, verifies `profile.user_id == current_user.id`.
  - If caller is recruiter, verifies an active, approved consent record in `recruiter_athlete_access`.
  - Unauthenticated requests receive HTTP 401 Unauthorized; unauthorized recruiters receive HTTP 403 Forbidden.

### 3.2 Feature Construction and Leakage Prevention
- **File**: `backend/ml/features/pipeline.py` (`transform_records`, `prepare_xy`)
- **Verification**:
  - Athlete records are strictly ordered chronologically by `trial_sequence`.
  - Missing prior metrics for first trials ($k=1$) are imputed using training-set cohort means or population baseline (4.60s).
  - Target value (`target_metric_value`) is strictly excluded from feature matrix $X$ (`prepare_xy` extracts $X$ independently and only copies $y$ when present during offline training).
  - Guarantees **zero target leakage** across all trials.

### 3.3 Strategy Dispatch Logic
- **File**: `backend/ml/inference/service.py` (`predict`)
- **Verification**:
  - Inspects `prior_metric_value` and `trial_sequence`:
    - **$k=1$ (Cold Start)**: When `prior_val is None` or `trial_seq == 1`, dispatches to `cold_start_demographic_tree`. Generates forecast using trained Gradient Boosting model and applies $q_{k1} = \pm 0.1635\text{ s}$ margin.
    - **$k \ge 2$ (Repeat Trial)**: When `prior_val` is present, dispatches to `historical_persistence_longitudinal`. Forecasts $\hat{y} = \text{prior\_metric\_value}$ and applies $q_{ksub} = \pm 0.0300\text{ s}$ margin.
  - Optional mode `calibration_mode="trajectory"` applies simultaneous athlete-level envelope margin $q_{\text{traj}} = \pm 0.1635\text{ s}$.

### 3.4 Conformal Interval Calculation
- **File**: `backend/ml/evaluation/explainability.py` (`generate_explanation`)
- **Verification**:
  - Generates exact finite-sample split conformal prediction intervals:
    $$\text{CI} = [\max(3.0, \hat{y} - q), \hat{y} + q]$$
  - Bounds satisfy $\text{lower\_bound} \le \hat{y} \le \text{upper\_bound}$ at all times.
  - Accompanies intervals with explicit frequentist coverage notice under exchangeability assumptions.

### 3.5 Database Audit Isolation
- **Verification**:
  - `InferenceService.predict()` inserts audit logging exclusively into `ml_predictions` (`backend/app/database/models/ai.py`).
  - Empirical measurement tables (`performance_records`, `athlete_profiles`) are strictly read-only during inference.
  - Automated verification test `test_prediction_logging_isolation` confirms that `performance_records` row count is unchanged before and after inference.

### 3.6 Frontend Rendering
- **File**: `src/components/Athlete/AIInsights.tsx`
- **Verification**:
  - Displays prominent Amber/Yellow experimental badge: `EXPERIMENTAL PROTOTYPE (BENCHMARK DATA)`.
  - Displays exact strategy (`Cold-Start Demographic Model` vs `Longitudinal Persistence Forecaster`).
  - Renders exact lower and upper bounds formatted with units (e.g., `4.39s – 4.71s`).
  - Renders explicit disclaimer: *"Trained on synthetic combine benchmark data. Not validated for clinical diagnoses or contract-binding scouting decisions."*

---

## 4. Audit Verdict

The runtime inference path is **verified and fully aligned**. Zero target leakage is preserved, demographic cold-starts function safely, repeat combine trials benefit from tightly calibrated persistence bounds ($\pm 30\text{ ms}$), and empirical performance records remain untainted.
