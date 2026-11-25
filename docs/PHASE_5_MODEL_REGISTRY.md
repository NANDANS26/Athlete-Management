# PHASE 5: MODEL REGISTRY & ARTIFACT PACKAGING REPORT

**Document ID:** `PHASE_5_MODEL_REGISTRY`  
**Registry Storage:** PostgreSQL tables `ml_models` and `ml_model_versions`  
**Artifact Storage:** `backend/ml/artifacts/`  

---

## 1. Registered Models in PostgreSQL

```sql
SELECT id, name, task_type, description FROM ml_models;
-- id: 2
-- name: SprintTrajectoryForecaster
-- task_type: regression
-- description: Supervised gradient boosted regression model forecasting future sprint metrics with confidence intervals.
```

```sql
SELECT id, model_id, version_tag, is_active, model_artifact_path, trained_at FROM ml_model_versions;
-- id: a2970c6e-89b2-4a75-9dfb-8bb814849980
-- model_id: 2
-- version_tag: v1.0.0
-- is_active: true
-- model_artifact_path: backend/ml/artifacts/champion_model_v1.joblib
-- trained_at: 2026-11-25 15:41:44 UTC
```

---

## 2. Artifact Package Structure

The serialized bundle at `backend/ml/artifacts/champion_model_v1.joblib` packages:
1. `model`: Scikit-learn `GradientBoostingRegressor` with fitted weights and trees.
2. `feature_pipeline`: Preprocessor containing categorical encoding vocabulary and feature ordering.
3. `explainer`: `AthleticExplainabilityEngine` instantiated with feature importances and residual standard error.
4. `version_tag`: Semantic version string `v1.0.0`.
5. `evaluation_metrics`: JSON dictionary of test set MAE, RMSE, R², and subgroup performance.
6. `baseline_comparison`: Metrics across Persistence, Cohort Mean, and Ridge baselines.

---

## 3. Deserialization & Integrity Verification

A dedicated unit test (`test_inference_service_artifact_loading` in `backend/tests/ml/test_inference_service.py`) executes automated deserialization verification on every test run, confirming:
- Model loads without missing dependency errors.
- Preprocessor aligns features with exact trained schema.
- Inference produces consistent numerical output from stored artifact.
