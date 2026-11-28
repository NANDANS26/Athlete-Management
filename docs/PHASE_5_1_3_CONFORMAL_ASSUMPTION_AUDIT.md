# PHASE 5.1.3 — CONFORMAL PREDICTION ASSUMPTION AUDIT REPORT

## 1. Executive Summary

This forensic audit evaluates the theoretical validity, finite-sample formulas, and empirical performance of split conformal prediction across all three calibration objectives implemented in `SprintTrajectoryForecaster v1.2.0`.

```
+------------------------------------+--------------------------+-----------------------+-----------------------------+-------------------------------+
| Objective                          | Calibration Cohort       | Theoretical Status    | Calibrated Margin           | Test Holdout Coverage         |
+------------------------------------+--------------------------+-----------------------+-----------------------------+-------------------------------+
| Objective A: Cold-Start (k = 1)    | n = 37 (1 per athlete)   | VERIFIED              | +/- 0.1635 s                | 97.37% (37 / 38 athletes)     |
| Objective B: Repeat Trial (k >= 2) | n = 188 (37 athletes)    | VERIFIED W/ LIMITS    | +/- 0.0300 s (row-level)    | 93.12% (176 / 189 rows)       |
|                                    |                          |                       | +/- 0.0400 s (athlete-max)  | 100.0% (38 / 38 athletes)     |
| Objective C: Trajectory Envelope   | n_ath = 37 (1 per athlete| VERIFIED              | +/- 0.1635 s                | 97.37% (37 / 38 trajectories) |
+------------------------------------+--------------------------+-----------------------+-----------------------------+-------------------------------+
```

---

## 2. Objective A: Cold-Start Prediction Audit ($k=1$)

### 2.1 Audit Criteria Verification
- **One Score per Athlete**: VERIFIED. Each of the 37 calibration athletes has exactly one initial combine trial ($k=1$).
- **Athlete Disjointness**: VERIFIED. Calibration athletes are strictly disjoint from test athletes ($\text{Val} \cap \text{Test} = \emptyset$).
- **Prediction Model**: VERIFIED. `GradientBoostingRegressor` trained strictly on demographic biometrics and historical cohort means.
- **Finite-Sample Quantile Index**:
  $$p = \frac{\lceil (n + 1)(1 - \alpha) \rceil}{n} = \frac{\lceil (37 + 1)(0.90) \rceil}{37} = \frac{\lceil 34.2 \rceil}{37} = \frac{35}{37} \approx 0.945946$$
- **Residual Distribution (Validation $k=1$)**:
  - $\text{Min} = 0.0032\text{ s}$
  - $\text{P25} = 0.0371\text{ s}$
  - $\text{Median (P50)} = 0.0731\text{ s}$
  - $\text{P75} = 0.1189\text{ s}$
  - $\text{P90} = 0.1532\text{ s}$
  - $\text{Max} = 0.1690\text{ s}$
- **Calibrated Conformal Margin**:
  $$q_{k1} = \text{Quantile}(R_{\text{val}, k=1}, 0.945946) = \pm 0.163458\text{ s} \approx \pm 0.1635\text{ s}$$
- **Holdout Test Empirical Coverage**:
  - Test observations: $n_{\text{test}} = 38$
  - Covered observations: $37$
  - Uncovered observations: $1$ (Athlete `ath_bench_0189` with residual $0.2208\text{ s}$)
  - Exact Empirical Coverage: $37 / 38 = 97.37\%$ (surpasses $90\%$ nominal).

---

## 3. Objective B: Repeat-Trial Prediction Audit ($k \ge 2$)

### 3.1 Exchangeability Assessment
In Objective B, the validation split contains 188 repeat combine observations belonging to 37 athletes (averaging 5.08 observations per athlete).

> [!WARNING]
> **Longitudinal Clustering & Exchangeability Violation**:
> Standard split conformal prediction assumes row-level exchangeability: $(X_1, Y_1), \dots, (X_n, Y_n), (X_{n+1}, Y_{n+1})$ are exchangeable. However, repeated trials from the same athlete are correlated repeated measurements. Athlete-level separation across partitions guarantees independence between cohorts, but does **not** guarantee independence of repeated observations within a cohort.

### 3.2 Evaluation of Candidate Methodologies

```
+--------------------------------------+------------+----------+-------------------+------------------------------------------------------------------------+
| Methodology                          | Unit       | Cohort n | Calibrated Margin | Theoretical Coverage Guarantee & Limitations                           |
+--------------------------------------+------------+----------+-------------------+------------------------------------------------------------------------+
| 1. Row-Level Split Conformal         | Row        | n = 188  | +/- 0.0300 s      | Marginal coverage holds only for a random trial of a random athlete;   |
|                                      |            |          |                   | does not guarantee simultaneous validity across an athlete's career.   |
| 2. Athlete-Level Max Repeat Residual | Athlete    | n = 37   | +/- 0.0400 s      | Rigorously exchangeable at athlete level. Simultaneous coverage over   |
|                                      |            |          |                   | all repeat trials for 90% of athletes.                                 |
| 3. Trial-Index Specific Conformal    | Trial Step | Variable | Varied            | Impractical: sample sizes for k>=6 (n < 25) are too small for valid    |
|                                      |            |          |                   | finite-sample conformal quantiles.                                     |
+--------------------------------------+------------+----------+-------------------+------------------------------------------------------------------------+
```

### 3.3 Comparative Numerical Results on Holdout Test Set ($n=189$ rows, 38 athletes)
- **Method 1 (Row-Level Split, $q = \pm 0.0300\text{ s}$)**:
  - Test Rows Covered: $176 / 189 = 93.12\%$
  - Uncovered Rows: 13
  - Satisfies nominal 90% threshold empirically, but exchangeability holds only under random trial sampling.
- **Method 2 (Athlete-Level Max Repeat, $q = \pm 0.0400\text{ s}$)**:
  - Test Rows Covered: $189 / 189 = 100.00\%$
  - Test Athletes Entirely Covered on All Repeat Trials: $38 / 38 = 100.00\%$
  - Rigorously exchangeable, conservative, fully protects the athlete's career trajectory with an additional margin of only $10\text{ ms}$ ($0.0400\text{ s}$ vs $0.0300\text{ s}$).

---

## 4. Objective C: Simultaneous Trajectory Prediction Audit

### 4.1 Audit Criteria Verification
- **One Score per Athlete**: VERIFIED. Nonconformity score is defined as the maximum absolute residual across all combine trials for athlete $i$:
  $$R_i = \max_{k \in \{1, \dots, K_i\}} |y_{i, k} - \hat{y}_{i, k}|$$
- **Variable Trajectory Lengths**: VERIFIED. Athletes have differing trajectory lengths ($K_i \in [4, 8]$). Taking the supremum over the athlete's observed trials accounts for varying sequence lengths without bias.
- **Quantile Index**: $p = \lceil (37 + 1)(0.90) \rceil / 37 = 35 / 37 \approx 0.945946$.
- **Validation Max Residuals**:
  The maximum residual across an athlete's entire trajectory sequence almost always occurs on trial $k=1$. Consequently:
  $$q_{\text{traj}} = q_{k1} = \pm 0.163458\text{ s} \approx \pm 0.1635\text{ s}$$
- **Holdout Test Trajectory Coverage**:
  - Test Athletes: $n = 38$
  - Athletes with 100% of combine trials inside $[\hat{y} - q_{\text{traj}}, \hat{y} + q_{\text{traj}}]$: $37 / 38 = 97.37\%$.
  - Exactly one test athlete (`ath_bench_0189`) exceeded the bound on trial 1 ($0.2208\text{ s}$).

---

## 5. Audit Classification & Recommendations

- **Objective A ($k=1$)**: **VERIFIED** (Rigorously valid, finite-sample corrected, 97.37% test coverage).
- **Objective B ($k \ge 2$)**: **VERIFIED WITH LIMITATIONS**
  - Row-level margin ($q = \pm 0.0300\text{ s}$) achieves 93.12% empirical test coverage, but within-subject correlation limits its theoretical claim to marginal single-trial draws.
  - The athlete-level max repeat margin ($q = \pm 0.0400\text{ s}$) is recommended for applications requiring clustered exchangeability guarantees.
- **Objective C (Trajectory)**: **VERIFIED** (Rigorously valid, 97.37% full-trajectory coverage).
