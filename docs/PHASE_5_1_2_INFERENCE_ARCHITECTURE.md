# PHASE 5.1.2 — DUAL-PATH INFERENCE ARCHITECTURE SPECIFICATION

## 1. Architectural Philosophy

Prior implementations attempted to use a single machine learning model (e.g., Gradient Boosting or Random Forest) for all prediction horizons. This produced a statistical dilemma:
- A tree model predicting repeat trials achieves inferior MAE compared to simple athlete persistence, while its residuals introduce unneeded variance.
- Attempting to cover both initial baseline demographic uncertainty and repeat combine trials with a single conformal margin produces either undercoverage on cold starts or needlessly wide intervals on experienced athletes.

The Phase 5.1.2 architecture decouples inference into a **Task-Specific Dual-Path Engine**:

```mermaid
flowchart TD
    Req([Inference Request: athlete_id, metric_code]) --> QueryDB[Query Athlete Profile & History]
    QueryDB --> CheckHistory{Has Prior Verified Combine Marks?}
    
    CheckHistory -- "No (k = 1, Cold Start)" --> PathA[Path A: Cold-Start Demographic Tree]
    CheckHistory -- "Yes (k >= 2, Repeat Trial)" --> PathB[Path B: Longitudinal Persistence Engine]
    
    PathA --> TreePredict[GradientBoostingRegressor.predict]
    TreePredict --> TreeMargin[Apply k1 Margin: +/- 0.1635s]
    
    PathB --> PersistPredict[Extract Most Recent Verified Mark]
    PersistPredict --> PersistMargin[Apply ksub Margin: +/- 0.0300s]
    
    TreeMargin --> FormCI[Form Finite-Sample Interval: lower, upper]
    PersistMargin --> FormCI
    
    FormCI --> GenExplain[AthleticExplainabilityEngine: Generate Non-Causal Drivers]
    GenExplain --> AuditLog[(Log to ml_predictions Table)]
    AuditLog --> RetAPI[Return API Payload with Strategy & Calib Metadata]
```

---

## 2. Component Specifications

### 2.1 Path A: Cold-Start Demographic Tree Forecaster
- **Trigger**: Athlete has zero historical performance records for the target metric code (`prior_metric_value is None` or `trial_sequence == 1`).
- **Feature Extraction**: Biometrics extracted directly from `AthleteProfile` (age, height, weight, BMI, sport, position, gender). Missing prior combine fields are imputed using training-partition cohort averages.
- **Model Execution**: `GradientBoostingRegressor` (Scikit-Learn).
- **Conformal Margin**: $q_{k1} = \pm 0.1635\text{ s}$.
- **Strategy Code**: `cold_start_demographic_tree`.

### 2.2 Path B: Longitudinal Persistence Forecaster
- **Trigger**: Athlete has logged at least one verified performance mark (`prior_metric_value` is present).
- **Model Execution**: Deterministic autoregressive persistence:
  $$\hat{y}_{t} = y_{t-1}$$
- **Conformal Margin**: $q_{ksub} = \pm 0.0300\text{ s}$ ($30\text{ ms}$).
- **Strategy Code**: `historical_persistence_longitudinal`.

### 2.3 Trajectory Calibration Mode (Opt-In)
- **Trigger**: Caller explicitly requests `calibration_mode="trajectory"`.
- **Conformal Margin**: $q_{\text{traj}} = \pm 0.1635\text{ s}$.
- **Guarantee**: Simultaneous coverage over all combine trials for the athlete with probability $\ge 90\%$.

---

## 3. Explainability and Non-Causal Transparency

The `AthleticExplainabilityEngine` generates transparent, non-causal narratives:
- **For Cold Start**: Highlights demographic cohort correlations:
  *"Projected 40-yard dash baseline of 4.56s [4.40s, 4.72s] derived from demographic benchmarks (age, BMI, position cohort). Observational correlative projection only."*
- **For Repeat Trials**: Highlights autoregressive persistence:
  *"Forecast of 4.52s [4.49s, 4.55s] derived from athlete's prior combine mark (4.52s). Longitudinal combine trials exhibit high temporal persistence."*
- Strictly avoids biological, physiological, or genetic causal assertions.
