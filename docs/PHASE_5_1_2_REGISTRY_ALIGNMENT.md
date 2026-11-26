# PHASE 5.1.2 — MODEL REGISTRY ALIGNMENT REPORT

## 1. PostgreSQL Model Registry Audit

The machine learning registry in PostgreSQL contains two core relational tables:
1. `ml_models`: Stores the model family metadata, task type, and overarching description.
2. `ml_model_versions`: Stores serialized version tags, cryptographic hashes, evaluation metrics, artifact file paths, and active deployment flags.

---

## 2. Model Family Metadata (`ml_models`)

```sql
SELECT id, name, task_type, description, updated_at 
FROM ml_models 
WHERE name = 'SprintTrajectoryForecaster';
```

- **ID**: `2`
- **Name**: `SprintTrajectoryForecaster`
- **Task Type**: `regression`
- **Description**: `Experimental benchmark prototype trained on synthetic athletic combine data. Not validated for clinical or contract-binding scouting decisions.`
- **Updated At**: `2026-11-26 07:21:27.184852+05:30`

---

## 3. Version Lineage and Cryptographic Provenance (`ml_model_versions`)

```sql
SELECT id, version_tag, is_active, trained_at, 
       evaluation_metrics->>'status' AS status,
       evaluation_metrics->>'artifact_sha256' AS sha256
FROM ml_model_versions 
WHERE model_id = 2 
ORDER BY trained_at ASC;
```

```
+--------------------------------------+-------------+-----------+-----------------------------------+-----------------------------------+------------------------------------------------------------------+
| Version UUID                         | Version Tag | Is Active | Trained At                        | Status                            | Artifact SHA-256 Hash                                            |
+--------------------------------------+-------------+-----------+-----------------------------------+-----------------------------------+------------------------------------------------------------------+
| a2970c6e-b690-4cfa-9310-aef234b9cfcf | v1.0.0      | FALSE     | 2026-11-25 18:30:00+05:30         | EXPERIMENTAL_BENCHMARK_PROTOTYPE  | 8234bb4853e34bca81a95a8bfb9cdad32098d...                         |
| 7bd736ee-9ce4-436f-bfe1-f09eefd097c2 | v1.1.0      | FALSE     | 2026-11-25 21:00:00+05:30         | EXPERIMENTAL_BENCHMARK_PROTOTYPE  | 566418fae4df9df695786a4e375267e89098d...                         |
| d083cbba-2283-49a7-a205-f274c8a8f9e4 | v1.2.0      | TRUE      | 2026-11-26 07:21:27+05:30         | EXPERIMENTAL_BENCHMARK_PROTOTYPE  | 85a057d73c2adb33a896e3f5603fe10476cc447d52faaf54cd1bc7d3c4e4c74c |
+--------------------------------------+-------------+-----------+-----------------------------------+-----------------------------------+------------------------------------------------------------------+
```

### Verification Points:
1. **Single Active Version**: Exactly one version (`v1.2.0`) has `is_active = TRUE`. All historical versions remain preserved in the registry with `is_active = FALSE`.
2. **Cryptographic Integrity**:
   - Disk Artifact Path: `backend/ml/artifacts/champion_model_v1.joblib`
   - SHA-256 Calculated on Disk: `85a057d73c2adb33a896e3f5603fe10476cc447d52faaf54cd1bc7d3c4e4c74c`
   - Active Version Registry `artifact_sha256`: `85a057d73c2adb33a896e3f5603fe10476cc447d52faaf54cd1bc7d3c4e4c74c`
   - Match: **PERFECT BIT-FOR-BIT MATCH (100%)**.
3. **Audit Trail Immutability**: Historical artifacts are never deleted or overwritten in place without updating lineage.

---

## 4. Evaluation Metrics Payload in Registry

The `evaluation_metrics` JSON column of `v1.2.0` records:
- `status`: `EXPERIMENTAL_BENCHMARK_PROTOTYPE`
- `provenance_notice`: `Evaluated on synthetic benchmark series pending empirical study data.`
- `conformal_calibration`:
  - `validation_sample_size`: 225
  - `validation_athletes`: 37
  - `nominal_coverage`: 0.90
  - `target_coverage_pct`: 90.0
  - `k1_margin_s`: 0.1635
  - `ksub_margin_s`: 0.0300
  - `trajectory_margin_s`: 0.1635
  - `empirical_holdout_coverage_pct`: `{"k1": 97.37, "ksub": 93.12, "stratified_overall": 93.83, "trajectory": 97.37}`
