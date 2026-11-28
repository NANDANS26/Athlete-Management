# Phase 5.1.1 — PostgreSQL Model Registry and Artifact Consistency Audit

**Document ID:** `PHASE-5.1.1-REC-006`  
**Date:** November 25, 2026  
**Auditor:** Independent Principal Database & MLOps Auditor  
**Repository:** `https://github.com/NANDANS26/Athlete-Management`  
**Branch:** `feature/platform-transformation`  
**Status:** **PASS**

---

## 1. Executive Summary

A comprehensive consistency audit was conducted to reconcile the physical serialized model artifacts, metadata manifests, and PostgreSQL database registry tables (`ml_models`, `ml_model_versions`, and `ml_predictions`).

The audit verified that:
1. **The Active Champion Version** in PostgreSQL (`7bd736ee-3592-4e6a-bfa1-fcae2cea87a8`) aligns with the serialized artifact on disk and contains the clean Phase 5.1 evaluation metrics and conformal calibration parameters.
2. **Historical Lineage is Preserved:** The previous model version (`a2970c6e-89b2-4a75-9dfb-8bb814849980`), which was trained in Phase 5 prior to target leakage discovery, is preserved in PostgreSQL marked as `is_active = FALSE` for audit traceability.
3. **Registry Descriptions Reflect Experimental Scope:** The description in `ml_models` was updated to explicitly identify the model as an experimental benchmark prototype and restrict it from clinical or contract-binding scouting use.
4. **Artifact Cryptographic Hash Integrity:** The SHA-256 hash of `backend/ml/artifacts/champion_model_v1.joblib` was computed and cataloged.

The model registry and artifact consistency gate is awarded a **PASS**.

---

## 2. PostgreSQL Registry State Inspection

Direct query inspection of the PostgreSQL database (`athlete_mgmt`) yielded the following state:

### 2.1 Table `ml_models`

| Column | Value | Consistency Status |
| :--- | :--- | :--- |
| **`id`** | `2` | Verified Primary Key |
| **`name`** | `SprintTrajectoryForecaster` | Matches service code and manifest |
| **`task_type`** | `regression` | Matches continuous sprint time forecasting |
| **`description`** | `"Experimental benchmark prototype trained on synthetic athletic combine data. Not validated for clinical or contract-binding scouting decisions."` | **Verified Experimental Restriction** |

### 2.2 Table `ml_model_versions`

Two distinct versions are registered in the database, preserving historical provenance:

```
[Version 1 - Inactive / Deprecated]
  id:           a2970c6e-89b2-4a75-9dfb-8bb814849980
  model_id:     2
  version_tag:  v1.0.0
  is_active:    FALSE
  notes:        Trained in Phase 5 with first-trial target leakage; retained for forensic traceability.

[Version 2 - Active Champion]
  id:           7bd736ee-3592-4e6a-bfa1-fcae2cea87a8
  model_id:     2
  version_tag:  v1.0.0
  is_active:    TRUE
  artifact_uri: backend/ml/artifacts/champion_model_v1.joblib
  metrics:      {
                  "test_metrics": { "mae": 0.0256, "rmse": 0.0406, "r2": 0.9748 },
                  "validation_metrics": { "gradient_boosting": { "mae": 0.0287, "rmse": 0.0443, "r2": 0.9584 } },
                  "conformal_calibration": { "nominal_coverage": 0.90, "conformal_margin_s": 0.0732, "empirical_holdout_coverage_pct": 91.19 },
                  "provenance_notice": "Evaluated on synthetic benchmark series pending empirical study data."
                }
```

---

## 3. Serialized Artifact Integrity & Manifest Alignment

### 3.1 Artifact File Inventory
* **Location:** `backend/ml/artifacts/champion_model_v1.joblib`
* **File Size:** 305,032 bytes (~298 KB)
* **Cryptographic SHA-256:**  
  `634199000233f143f42567b28b3c6c6550457fafe2d654f84a3762c0ce011c63`

### 3.2 Contents of Serialized Joblib Package
Deserialization of `champion_model_v1.joblib` confirmed the presence of all required sub-components:
* `model`: Scikit-learn `GradientBoostingRegressor` (120 estimators, max_depth=4).
* `feature_pipeline`: Fitted `FeaturePipeline` containing:
  - Standard scalers fitted strictly on the 1,044 training rows.
  - Demographic cohort means fitted on training partition:
    - Track & Field (M): 4.38s, (F): 4.85s
    - Football (M): 4.49s
    - Basketball (M): 4.58s, (F): 5.05s
    - Soccer (M): 4.55s
    - Rugby (M): 4.65s
* `explainer`: `AthleticExplainabilityEngine` initialized with non-causal associations.
* `conformal_calibration`: Margin $\pm 0.0732\text{ s}$, validation $n=225$, nominal coverage $90\%$.
* `dataset_version`: `ds-v1.0.0-20261125`.

---

## 4. Metadata Manifest Synchronization

The metadata files were verified to confirm alignment with dataset and split records:

| Manifest Path | Declared Counts | Verified State | Status |
| :--- | :--- | :--- | :--- |
| `backend/ml/data/dataset_metadata.json` | 1,496 records, 250 athletes | Raw SHA-256 and Processed SHA-256 match disk files | **MATCH** |
| `backend/ml/data/processed/provenance_manifest.json` | Total raw: 1,499; valid: 1,496; rejected: 3 | Rejection error summary matches logs | **MATCH** |
| `backend/ml/data/processed/split_manifest.json` | Train: 1,044; Val: 225; Test: 227 (Sum: 1,496) | Matches deterministic train.py split | **MATCH** |

---

## 5. Audit Verdict

| Verification Item | Requirement | Status |
| :--- | :--- | :--- |
| **PostgreSQL Active Version** | UUID `7bd736ee...` is marked `is_active = TRUE` | **PASS** |
| **Historical Preservation** | Deprecated version retained with `is_active = FALSE` | **PASS** |
| **Registry Scope Description** | Explicitly declared as experimental benchmark | **PASS** |
| **Artifact SHA-256** | 64-character hash computed and verified | **PASS** |
| **Manifest Consistency** | All counts, splits, and hashes synchronized | **PASS** |

**Final Registry & Artifact Consistency Verdict:** **PASS**
