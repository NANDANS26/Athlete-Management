# PHASE 4: FEATURE ENGINEERING SPECIFICATION

**Document ID:** `PHASE_4_FEATURE_ENGINEERING`  
**Model Focus:** Model A — Athletic Performance Trajectory & Metric Forecasting  
**Author:** Principal Machine Learning Engineer & MLOps Architect  
**Status:** Approved for Implementation  

---

## 1. Feature Architecture & Leakage Safeguards

To forecast an athlete's next performance metric value $y_{i, t}$ at evaluation session $t$, the feature pipeline generates a structured vector $X_{i, t}$ satisfying strict causality and leakage constraints:

$$\forall x \in X_{i, t}, \quad \text{timestamp}(x) < t$$

### Non-Negotiable Leakage Rules:
1. **Zero Future Information:** All historical aggregates (rolling mean, personal best, rate of progress, prior trial value) are computed strictly over observations index $j < k$ for athlete $i$.
2. **Athlete Group Partitioning:** Train, validation, and holdout test splits are partitioned strictly by `athlete_uuid`. No athlete in the training set appears in validation or testing, preventing memorization of athlete-specific baseline offsets.
3. **Split Isolation for Group Statistics:** Any global normalizations (such as sport-position benchmark statistics) are fitted solely on the training fold and applied to validation/test folds without updating parameters.

---

## 2. Engineered Feature Taxonomy

| Feature Name | Type | Formula / Definition | Imputation / Default Strategy | Sports Science Rationale |
|---|---|---|---|---|
| `prior_metric_value` | Continuous ($s$) | Metric value at immediately preceding trial $t_{k-1}$ | Median of cohort if first trial ($k=1$) + `is_first_trial` flag | Immediate prior state is the strongest autoregressive baseline. |
| `historical_best_metric`| Continuous ($s$) | $\min_{j < k} \{y_{i, j}\}$ (for sprint); $\max_{j < k} \{y_{i, j}\}$ (for jump) | `prior_metric_value` if $k=1$ | Represents biological ceiling / proven peak capability. |
| `historical_mean_metric`| Continuous ($s$) | $\frac{1}{k-1} \sum_{j=1}^{k-1} y_{i, j}$ | `prior_metric_value` if $k=1$ | Captures steady-state central tendency and reduces single-trial noise. |
| `metric_delta_prior` | Continuous ($s$) | $y_{i, k-1} - y_{i, k-2}$ ($0$ if $k < 2$) | $0.0$ + `is_first_trial` indicator | Measures recent performance momentum / trajectory acceleration. |
| `trial_sequence` | Discrete Integer | Trial index $k \in \{1, 2, \dots, N\}$ | None (always known) | Models progressive training experience and testing familiarity. |
| `days_since_first_trial`| Continuous (days)| $(t_k - t_1) \text{ in days}$ | $0.0$ | Cumulative elapsed training duration across the program. |
| `days_since_prior_trial`| Continuous (days)| $(t_k - t_{k-1}) \text{ in days}$ | $60.0$ (median training block) if $k=1$ | Measures length of intervening training/recovery period. |
| `days_rest` | Discrete Integer | Documented rest days prior to trial $[0, 30]$ | $3$ (standard pre-test taper) | Acute taper / neuromuscular readiness indicator. |
| `age` | Continuous (years)| Biological age at trial date | Mean cohort age if missing | Biological maturation, peak physical window, or age decline. |
| `height_cm` | Continuous ($cm$) | Stature | Mean of sport/position | Lever length, biomechanical stride length potential. |
| `weight_kg` | Continuous ($kg$) | Body mass | Mean of sport/position | Inertial mass and force-to-weight ratio denominator. |
| `bmi` | Continuous ($kg/m^2$)| $\text{weight\_kg} / (\text{height\_m})^2$ | Computed directly | Anthropometric density and body composition proxy. |
| `sport` | Categorical (one-hot)| Sporting discipline (Football, Track, Basketball, etc.) | One-hot encoded (trained categories only) | Sport-specific physical selection criteria. |
| `position` | Categorical (one-hot)| Position group (Wide Receiver, Sprinter, etc.) | One-hot encoded | Specific functional physiological demands. |
| `gender` | Categorical | Binary indicator ($M/F$) | One-hot encoded | Biological physiological performance distributions. |
| `is_first_trial` | Binary Flag | $1$ if $k=1$, else $0$ | None | Informs tree models of missing autoregressive history. |

---

## 3. Train / Validation / Test Splitting Protocol

1. **Stratified Group Split:** Grouped by `athlete_uuid` and stratified by `sport`.
2. **Ratios:**
   - **Training Set:** 70% of athletes ($\approx 175$ athletes).
   - **Validation Set:** 15% of athletes ($\approx 37$ athletes).
   - **Holdout Test Set:** 15% of athletes ($\approx 38$ athletes).
3. **Holdout Policy:** The holdout test set is sealed during feature exploration and hyperparameter tuning, evaluated strictly once for final reporting.
