# PHASE 5: MODEL DEVELOPMENT & HYPERPARAMETER SPECIFICATION

**Document ID:** `PHASE_5_MODEL_DEVELOPMENT`  
**Dataset Version:** `ds-v1.0.0-20261125`  
**Author:** Principal Machine Learning Engineer  
**Status:** Champion Model Registered  

---

## 1. Candidate Architectures & Selection Rationales

### Architecture 1: Random Forest Regressor (`RandomForestModel`)
- **Rationale:** Non-parametric ensemble of decorrelated decision trees. Well-suited for tabular data with mixed continuous biometrics and categorical sports attributes. Resilient to outliers and non-linear feature interactions without requiring extensive feature scaling.
- **Hyperparameter Configuration:**
  - `n_estimators`: 150
  - `max_depth`: 6
  - `min_samples_split`: 4
  - `random_state`: 42

### Architecture 2: Gradient Boosted Decision Trees (`GradientBoostingModel`) — Champion Model
- **Rationale:** Sequential additive boosting minimizing squared error loss. Models subtle non-linear residual progressions, learning neuromuscular adaptation curves and recovery effects with high precision.
- **Hyperparameter Configuration:**
  - `n_estimators`: 120
  - `learning_rate`: 0.05
  - `max_depth`: 4
  - `subsample`: 0.85
  - `loss`: `squared_error`
  - `random_state`: 42

---

## 2. Training Protocol & Leakage Controls

1. **Athlete Group Partitioning:** Grouped split by `athlete_uuid` (Train: 175 athletes, 1,044 rows; Val: 37 athletes, 225 rows; Holdout Test: 38 athletes, 227 rows). Zero athlete overlap across all folds.
2. **Strict Chronological Input Constraint:** For every evaluation $k$, features include only trials $j < k$. First trials ($k=1$) are flagged with `is_first_trial=1` with missing autoregressive statistics imputed to cohort priors.
3. **Overfitting Detection:** Training loss curves and validation loss monitored across boosting iterations; early plateauing observed with minimal generalization gap on holdout test data.
