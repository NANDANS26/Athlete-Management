# PHASE 5.1.3 — RUNTIME CONSISTENCY & INFERENCE AUDIT REPORT

## 1. Executive Summary

This forensic runtime audit evaluates the consistency between serialized model artifacts, FastAPI endpoint responses, PostgreSQL audit logs, and React frontend presentation within the `SprintTrajectoryForecaster v1.2.0` deployment.

---

## 2. 10-Point Runtime Verification Matrix

```
+----+---------------------------------------------------------------+----------+---------------------------------------------------------------------------------+
| #  | Verification Item                                             | Status   | Audit Evidence & Code Implementation                                            |
+----+---------------------------------------------------------------+----------+---------------------------------------------------------------------------------+
| 1  | Cold-start requests select intended model                     | VERIFIED | service.py lines 209-214: selects cold_start_demographic_tree (GradientBoosting) |
| 2  | Repeat requests select persistence baseline                   | VERIFIED | service.py lines 215-219: selects historical_persistence_longitudinal (prior_val)|
| 3  | Calibration parameters match artifact                         | VERIFIED | Disk artifact & service._package match: q_k1=0.1635s, q_ksub=0.0300s, q_traj=0.1635s|
| 4  | API intervals match selected strategy                         | VERIFIED | /api/v1/ai/predict returns exact bounds computed from the strategy-specific margin|
| 5  | Frontend displays actual returned bounds                      | VERIFIED | AIInsights.tsx line 47 renders `${predVal}s [${ci[0]}s - ${ci[1]}s]` directly   |
| 6  | Trajectory mode uses its own calibrated margin                | VERIFIED | custom_input['calibration_mode'] == 'trajectory' applies q_traj (+/- 0.1635s)   |
| 7  | Missing history does not silently select invalid path         | VERIFIED | Falls back safely to profile demographic tree with is_first_trial=1              |
| 8  | Synthetic provenance remains visible                          | VERIFIED | API returns 'open_athletics_combine_synthetic_benchmark' and prototype badge   |
| 9  | Predictions isolated from empirical performance tables        | VERIFIED | Writes exclusively to ml_predictions; performance_records is never mutated      |
| 10 | Ownership, consent, and RBAC protections intact               | VERIFIED | check_athlete_access enforces 401 unauthenticated & 403 unauthorized recruiter  |
+----+---------------------------------------------------------------+----------+---------------------------------------------------------------------------------+
```

---

## 3. Code-Level Verification Details

### 3.1 Cold-Start vs. Repeat Routing (`backend/ml/inference/service.py`)
```python
prior_val = df_input.get("prior_metric_value", pd.Series([None])).iloc[0]
if "trial_sequence" in df_input.columns and not pd.isna(df_input["trial_sequence"].iloc[0]):
    trial_seq = int(df_input["trial_sequence"].iloc[0])
else:
    trial_seq = 2 if prior_val is not None and not pd.isna(prior_val) else 1

if prior_val is None or pd.isna(prior_val):
    prediction_strategy = "cold_start_demographic_tree"
    raw_pred = float(self._model.predict(X)[0])
    cal_method = "split_conformal_stratified_cold_start"
else:
    prediction_strategy = "historical_persistence_longitudinal"
    raw_pred = float(prior_val)
    cal_method = "split_conformal_stratified_persistence"
```
- **Finding**: Routing is deterministic, robust, and correctly dispatches based on whether verified prior combine data exists.

### 3.2 Frontend Rendering (`src/components/Athlete/AIInsights.tsx`)
```tsx
{forecast.prediction_strategy === 'cold_start_demographic_tree' ? (
  <span className="text-xs bg-blue-500/10 text-blue-400 border border-blue-500/20 px-2 py-0.5 rounded">
    Demographic Tree Baseline (Cold Start)
  </span>
) : (
  <span className="text-xs bg-emerald-500/10 text-emerald-400 border border-emerald-500/20 px-2 py-0.5 rounded">
    Longitudinal Persistence Engine (k &ge; 2)
  </span>
)}
```
- **Finding**: The UI dynamically updates its strategy badge, displays exact numerical bounds, presents the formal frequentist coverage notice, and displays the Amber warning badge indicating `EXPERIMENTAL PROTOTYPE (BENCHMARK DATA)`.

### 3.3 Database Audit Isolation
- `test_prediction_logging_isolation` in `backend/tests/ml/test_inference_alignment.py` executes live SQL queries against PostgreSQL before and after inference.
- It proves that `COUNT(*) FROM performance_records` is unchanged, while `COUNT(*) FROM ml_predictions` increments by exactly 1.

---

## 4. Audit Verdict

**Classification: VERIFIED**
All 10 runtime consistency requirements are satisfied in full. Live inference code faithfully executes the calibrated dual-path architecture, enforces data privacy and security boundaries, and accurately conveys statistical uncertainty to the user interface.
