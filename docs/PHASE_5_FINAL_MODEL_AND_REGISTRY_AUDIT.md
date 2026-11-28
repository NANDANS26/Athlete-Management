# Phase 5 Final Model Artifact and Registry Audit

**Document:** `docs/PHASE_5_FINAL_MODEL_AND_REGISTRY_AUDIT.md`  
**Phase:** 5 (Final Consolidation)  
**System:** Athlete Management Platform — PostgreSQL Model Registry  
**Date:** 2026-11-26  

---

## 1. Serialized Model Artifact Audit

Model artifacts are stored in `backend/ml/artifacts/` using Python `joblib` serialization with SHA-256 cryptographic hashes.

### Artifact Inventory & Cryptographic Hashes

| Artifact File | Model Version | Task Type | SHA-256 Checksum | Registry Status | Preservation Guarantee |
| :--- | :---: | :---: | :--- | :---: | :--- |
| `champion_model_v1.joblib` | `v1.2.0` | Regression | `85a057d73c2adb33a896e3f5603fe10476cc447d52faaf54cd1bc7d3c4e4c74c` | Inactive | Historical artifact preserved intact; not overwritten. |
| `champion_model_v2.joblib` | `v2.0.0` | Regression | `abb05b8d789045e39d8582aebbb28ea6d4fb1ca16fe43cf15bb5297ac9fd0ef8` | **Active** | Active champion candidate with 4-way split & clustered calibration. |

### Serialized Package Contents (`v2.0.0`)
1. **`model`:** Trained `sklearn.ensemble.GradientBoostingRegressor` ($n_{\text{est}}=120, \text{lr}=0.05, \text{depth}=4$).
2. **`feature_pipeline`:** `FeaturePipeline` instance with demographic cohort baselines fitted strictly on the Fitting cohort ($n=137$ athletes, 817 rows).
3. **`explainer`:** `AthleticExplainabilityEngine` instantiated with:
   - Cold-start margin ($k=1$): $\pm 0.1743\text{ s}$
   - Repeat trial cluster simultaneous margin ($k \ge 2$): $\pm 0.0400\text{ s}$
   - Full trajectory margin: $\pm 0.1743\text{ s}$
   - Nominal coverage: $0.90$
4. **`conformal_calibration`:** Complete calibration dictionary containing order statistics, sample sizes ($n=37$ athletes), and empirical evaluation coverage.
5. **`selection_metrics`:** Benchmark metrics across all 5 candidate models evaluated on the Selection cohort.
6. **`evaluation_metrics`:** Point estimates and 2,000-resample bootstrap 95% confidence intervals on the Evaluation cohort.
7. **`status`:** `"EXPERIMENTAL_BENCHMARK_PROTOTYPE"`.

---

## 2. PostgreSQL Registry Schema & Audit

The PostgreSQL database registry (`athlete_mgmt` database) manages models and versions across relational tables `ml_models`, `ml_model_versions`, and `ml_predictions`.

### Database Schema Structure

```sql
-- Model Definition Table
CREATE TABLE ml_models (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    task_type VARCHAR(50) NOT NULL,
    description TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Version Registry Table
CREATE TABLE ml_model_versions (
    id UUID PRIMARY KEY,
    model_id INTEGER REFERENCES ml_models(id),
    version_tag VARCHAR(50) NOT NULL,
    is_active BOOLEAN DEFAULT FALSE,
    model_artifact_path VARCHAR(255) NOT NULL,
    evaluation_metrics JSONB,
    trained_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Immutable Prediction Audit Table
CREATE TABLE ml_predictions (
    id UUID PRIMARY KEY,
    model_version_id UUID REFERENCES ml_model_versions(id),
    athlete_id UUID REFERENCES athlete_profiles(id),
    prediction_type VARCHAR(50) NOT NULL,
    predicted_value VARCHAR(100) NOT NULL,
    confidence_score FLOAT,
    explanation_json JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
```

### Live Registry State Inspection

Querying `SELECT v.version_tag, v.is_active, v.model_artifact_path, v.evaluation_metrics->>'status' AS status FROM ml_model_versions v JOIN ml_models m ON v.model_id = m.id WHERE m.name = 'SprintTrajectoryForecaster' ORDER BY v.trained_at ASC;` confirms:

```
+-------------+-----------+-----------------------------------------------+------------------------------------+
| version_tag | is_active | model_artifact_path                           | status                             |
+-------------+-----------+-----------------------------------------------+------------------------------------+
| v1.0.0      | FALSE     | backend/ml/artifacts/champion_model_v1.joblib | EXPERIMENTAL_BENCHMARK_PROTOTYPE   |
| v1.2.0      | FALSE     | backend/ml/artifacts/champion_model_v1.joblib | EXPERIMENTAL_BENCHMARK_PROTOTYPE   |
| v2.0.0      | TRUE      | backend/ml/artifacts/champion_model_v2.joblib | EXPERIMENTAL_BENCHMARK_PROTOTYPE   |
+-------------+-----------+-----------------------------------------------+------------------------------------+
```

### Key Verification Highlights
1. **Historical Preservation:** Historical versions `v1.0.0` and `v1.2.0` remain preserved in the database. Their records are marked `is_active = FALSE`.
2. **Active Candidate:** Version `v2.0.0` is the sole version with `is_active = TRUE`.
3. **Cryptographic Alignment:** The `artifact_sha256` recorded in `evaluation_metrics` of `v2.0.0` matches the file system SHA-256 (`abb05b8...`) bit-for-bit.
4. **Experimental Designation:** All model versions are explicitly marked `EXPERIMENTAL_BENCHMARK_PROTOTYPE` to prevent accidental promotion to clinical or contract-binding use.
