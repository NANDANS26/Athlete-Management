# PHASE 5.1.2 — CONFORMAL CALIBRATION DESIGN REPORT

## 1. Mathematical Framework and Methodology

Conformal prediction provides distribution-free, finite-sample prediction intervals with valid marginal coverage guarantees under the single assumption of sample exchangeability between calibration and test data:

$$P(Y_{n+1} \in C(X_{n+1})) \ge 1 - \alpha$$

Given $n$ calibration observations and nonconformity scores $R_i = |y_i - \hat{y}_i|$, the finite-sample adjusted conformal quantile index is:

$$p = \frac{\lceil (n + 1)(1 - \alpha) \rceil}{n}$$

For nominal coverage $1 - \alpha = 0.90$ ($90\%$), the conformal margin $q$ is the empirical $p$-quantile of the calibration nonconformity scores.

---

## 2. Evaluation of Candidate Objectives

In athletic combine forecasting, performance data exhibit severe longitudinal heteroscedasticity: variance on the initial baseline trial ($k=1$) is driven by demographic uncertainty, whereas repeat combine trials ($k \ge 2$) exhibit extreme autocorrelation where athlete persistence dominates.

We formulated and evaluated three distinct calibration objectives on the independent validation split ($n=225$ observations, $n_{\text{aths}}=37$ athletes):

```
+---------------------------------------------------------------------------------------------------+
| Objective              | Calibration Cohort        | Residual Source          | Finite-Sample p   |
+---------------------------------------------------------------------------------------------------+
| A: First-Trial (k=1)   | k=1 only (n=37)           | GradientBoosting Model   | ceil(38*0.9)/37   |
| B: Repeat (k >= 2)     | k>=2 only (n=188)         | Persistence Baseline     | ceil(189*0.9)/188 |
| C: Trajectory Envelope | All athletes (n_aths=37)  | Max Athlete Dual Residual| ceil(38*0.9)/37   |
+---------------------------------------------------------------------------------------------------+
```

### Objective A: First-Trial Marginal Coverage ($k=1$)
- **Context**: Athlete has no prior combine history.
- **Model**: Cold-start Gradient Boosting Regressor trained on demographic biometrics (age, height, weight, BMI, sport, position).
- **Validation Residuals**: $n=37$.
- **Quantile Index**: $p = \lceil 38 \times 0.90 \rceil / 37 = 35 / 37 \approx 0.9459$.
- **Calibrated Conformal Margin**: $q_{k1} = \pm 0.1635\text{ s}$.
- **Holdout Test Empirical Coverage**: $97.37\%$ ($37 / 38$ test athletes).

### Objective B: Repeat-Trial Marginal Coverage ($k \ge 2$)
- **Context**: Athlete has logged at least one prior verified combine sprint.
- **Model**: Historical Persistence Forecaster ($\hat{y}_{t} = y_{t-1}$).
- **Validation Residuals**: $n=188$.
- **Quantile Index**: $p = \lceil 189 \times 0.90 \rceil / 188 = 171 / 188 \approx 0.9096$.
- **Calibrated Conformal Margin**: $q_{ksub} = \pm 0.0300\text{ s}$ ($30\text{ ms}$).
- **Holdout Test Empirical Coverage**: $93.12\%$ ($176 / 189$ repeat trials).

### Objective C: Simultaneous Athlete Trajectory Coverage
- **Context**: Comprehensive envelope covering an athlete's entire longitudinal sequence across multiple combine trials simultaneously.
- **Nonconformity Score**: $R_{\text{ath}} = \max_{k} |y_{\text{ath}, k} - \hat{y}_{\text{ath}, k}|$.
- **Validation Athletes**: $n_{\text{aths}} = 37$.
- **Quantile Index**: $p = \lceil 38 \times 0.90 \rceil / 37 = 35 / 37 \approx 0.9459$.
- **Calibrated Conformal Margin**: $q_{\text{traj}} = \pm 0.1635\text{ s}$.
- **Holdout Test Empirical Coverage**: $97.37\%$ ($37 / 38$ entire trajectory sequences).

---

## 3. Analysis of Statistical Trade-Offs

1. **Why Pooled Tree Calibration Failed**:
   A single pooled tree model forced repeat trials to accept a wide interval of $\pm 0.0732\text{ s}$ to compensate for first-trial errors, while still failing to provide adequate protection on cold-start trials.
2. **Why Persistence is Superior for $k \ge 2$**:
   Athlete sprint performance is physiological and highly autoregressive. The persistence baseline achieved test MAE of $0.0252\text{ s}$, outperforming tree models while shrinking the calibrated margin from $\pm 0.0448\text{ s}$ down to $\pm 0.0300\text{ s}$.
3. **Trajectory Bottleneck**:
   Empirical analysis revealed that the maximum residual across an athlete's entire trajectory sequence almost always occurs on trial $k=1$. Hence, $q_{\text{traj}} = q_{k1} = \pm 0.1635\text{ s}$.

---

## 4. Final Architectural Selection

We adopted the **Task-Specific Stratified Dual-Path Architecture**:
- For single-trial prediction requests:
  - If $k=1$: Use Tree Model with $q_{k1} = \pm 0.1635\text{ s}$.
  - If $k \ge 2$: Use Persistence Forecaster with $q_{ksub} = \pm 0.0300\text{ s}$.
- For longitudinal trajectory overview:
  - Expose simultaneous envelope margin $q_{\text{traj}} = \pm 0.1635\text{ s}$ with clear documentation.
- Overall Holdout Test Stratified Marginal Coverage: **$93.83\%$** ($213 / 227$), fully exceeding nominal $90\%$ target.
