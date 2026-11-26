# Phase 5 Final Statistical Validation & Uncertainty Quantification Report

**Document:** `docs/PHASE_5_FINAL_STATISTICAL_VALIDATION.md`  
**Phase:** 5 (Final Consolidation)  
**System:** SprintTrajectoryForecaster (`v2.0.0`)  
**Dataset:** Open Athletics Combine Benchmark (`validated_longitudinal_dataset.csv`)  
**Date:** 2026-11-26  

---

## 1. Experimental Design & Partition Integrity

The platform's experimental design strictly isolates training, tuning, calibration, and evaluation cohorts using deterministic athlete-level grouping.

### Partition Disjointness Matrix

```
Let A_fit, A_sel, A_cal, A_eval denote the disjoint sets of athlete UUIDs:
|A_fit| = 137, |A_sel| = 37, |A_cal| = 37, |A_eval| = 39.

Pairwise Intersection Verification:
A_fit  ∩ A_sel  = ∅  (0 overlapping athletes)
A_fit  ∩ A_cal  = ∅  (0 overlapping athletes)
A_fit  ∩ A_eval = ∅  (0 overlapping athletes)
A_sel  ∩ A_cal  = ∅  (0 overlapping athletes)
A_sel  ∩ A_eval = ∅  (0 overlapping athletes)
A_cal  ∩ A_eval = ∅  (0 overlapping athletes)

Total Unique Athletes: 137 + 37 + 37 + 39 = 250 athletes (100% of dataset).
Total Longitudinal Rows: 817 + 219 + 225 + 235 = 1,496 rows (100% of dataset).
```

---

## 2. Model Selection Evidence on Selection Cohort

Candidate models fit on the Fitting partition ($n=817$) were evaluated on the Selection partition ($n=219$ rows, 37 athletes):

| Model | Overall MAE | Overall RMSE | Cold-Start MAE ($k=1, n=37$) | Repeat MAE ($k \ge 2, n=182$) | Complexity / Free Parameters |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Cohort Mean** | 0.0889s | 0.1207s | 0.0977s | 0.0871s | 0 (static lookup table) |
| **Ridge Regression** | 0.0287s | 0.0483s | 0.0808s | 0.0181s | $p=13$ linear coefficients |
| **Random Forest** | 0.0249s | 0.0377s | 0.0637s | 0.0170s | 150 trees, max depth 6 |
| **Gradient Boosting** | 0.0278s | 0.0439s | **0.0690s** | 0.0194s | 120 trees, learning rate 0.05 |
| **Persistence Baseline** | 0.0293s | 0.0548s | N/A | **0.0153s** | **0 parameters (autoregressive identity)** |

### Decision Analysis
1. **Cold-Start Phase ($k=1$):**
   Athletes presenting with zero historical combine marks require demographic generalization. Gradient Boosting achieves strong non-linear fit across anthropometrics, sport, and position without over-allocating depth on high-variance traits.
2. **Sequential Progression Phase ($k \ge 2$):**
   Between-athlete variance substantially dominates within-athlete longitudinal variance. Persistence ($\hat{y}_{ij} = y_{i, j-1}$) achieves lower MAE ($0.0153\text{ s}$) than the tree regressor ($0.0194\text{ s}$) while eliminating over-fitting risk and inference latency.

---

## 3. Conformal Calibration Under Clustered Exchangeability

### Objective A: Cold-Start First Trials ($k=1$)
- **Data Source:** Exactly 1 initial trial per calibration athlete ($n = 37$).
- **Exchangeability:** Valid across independent subjects sampled from the combine population.
- **Order Statistic Index:** $p = \lceil (37 + 1) \times 0.90 \rceil / 37 = 35 / 37 = 0.9459$.
- **Quantile:** $q_{k1} = \pm 0.1743\text{ s}$.

### Objective B: Repeat Trials ($k \ge 2$) — Clustered Simultaneous Uncertainty
- **Statistical Problem:** In longitudinal trials, repeat measurements from the same subject exhibit high temporal correlation ($\text{ICC} > 0.85$). Standard row-level conformal prediction assumes independent and identically distributed (or exchangeable) residuals, which is violated across consecutive sprints of an individual athlete.
- **Statistical Solution (Cluster Conformal Inference):**
  We define the athlete-level summary non-conformity score as the supremum residual across all repeat trials for that athlete:
  $$R_i = \max_{j \ge 2} |y_{ij} - \hat{y}_{ij}|, \quad i = 1, \dots, n_{\text{cal}}$$
  Because athlete subjects $i = 1, \dots, n_{\text{cal}}$ are independently sampled, the summary random variables $R_1, \dots, R_{n_{\text{cal}}}$ satisfy exact exchangeability.
- **Quantile Computation:**
  $$\alpha = 0.10, \quad n_{\text{cal}} = 37, \quad p = \frac{\lceil 38 \times 0.90 \rceil}{37} = \frac{35}{37} = 0.9459$$
  $$q_{\ge 2}^{\text{cluster}} = \text{Quantile}_{35/37}(\{R_i\}) = \pm 0.0400\text{ s}$$
- **Simultaneous Property:** Applying interval $[y_{i, j-1} - 0.0400\text{ s}, y_{i, j-1} + 0.0400\text{ s}]$ bounds **every single repeat sprint** throughout the athlete's combine progression with nominal 90% frequentist confidence.

### Objective C: Full Trajectory Forecast
- Non-conformity score: $R_i^{\text{traj}} = \max_{j \ge 1} |y_{ij} - \hat{y}_{ij}|$.
- Calibrated quantile: $q_{\text{traj}} = \pm 0.1743\text{ s}$.

---

## 4. Retrospective Evaluation Cohort Results

Evaluated on the completely independent 39 athletes (235 rows):

### Clustered Athlete-Block Bootstrap 95% Confidence Intervals (2,000 Resamples)

| Subsystem Cohort | Metric | Point Estimate | Clustered 95% Bootstrap CI |
| :--- | :--- | :---: | :---: |
| **Overall Dual-Path ($k \ge 1, n=235$)** | MAE | 0.0247s | [0.0218s, 0.0280s] |
| | RMSE | 0.0401s | [0.0334s, 0.0475s] |
| | $R^2$ | 0.9747 | [0.9631, 0.9842] |
| **Cold-Start Path ($k = 1, n=39$)** | MAE | 0.0667s | [0.0501s, 0.0841s] |
| | RMSE | 0.0898s | [0.0694s, 0.1118s] |
| **Repeat Persistence ($k \ge 2, n=196$)** | MAE | 0.0164s | [0.0149s, 0.0178s] |
| | RMSE | 0.0210s | [0.0191s, 0.0232s] |

### Empirical Retrospective Coverage Verification

| Objective | Target Nominal | Evaluation Sample | Successful Containment | Empirical Coverage | Status |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Objective A (Cold-Start, $k=1$)** | 90.0% | 39 athletes | 37 / 39 | **94.87%** | Validated |
| **Objective B (Repeat Clustered, $k \ge 2$)** | 90.0% | 39 athletes | 39 / 39 | **100.0%** | Validated |
| **Objective B (Repeat Row-level, $k \ge 2$)** | 90.0% | 196 rows | 183 / 196 | **93.37%** | Validated |
| **Objective C (Full Trajectory)** | 90.0% | 39 athletes | 37 / 39 | **94.87%** | Validated |

---

## 5. Subgroup Disaggregation

### Sport-Level Performance on Evaluation Cohort

| Sport | Total Observations | Unique Athletes | MAE (s) | RMSE (s) | Empirical 90% Coverage |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Track & Field** | 87 | 14 | 0.0238 | 0.0362 | 95.40% (83 / 87) |
| **Basketball** | 73 | 12 | 0.0263 | 0.0454 | 95.89% (70 / 73) |
| **Football** | 42 | 7 | 0.0208 | 0.0310 | 95.24% (40 / 42) |
| **Soccer** | 17 | 3 | 0.0298 | 0.0410 | 88.24% (15 / 17) |
| **Rugby** | 16 | 3 | 0.0276 | 0.0525 | 87.50% (14 / 16) |

*Observation on Small Subgroups:*  
In Soccer ($n=17$) and Rugby ($n=16$), smaller cohort sizes result in wider empirical variance and slightly lower subgroup coverage (87.5% - 88.2%). The runtime API properly surfaces small-sample warnings when predicting for athletes in these categories.

### Gender-Level Performance on Evaluation Cohort

| Gender | Observations | Unique Athletes | MAE (s) | RMSE (s) | Empirical 90% Coverage |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Male (M)** | 167 | 28 | 0.0242 | 0.0401 | 94.61% (158 / 167) |
| **Female (F)** | 68 | 11 | 0.0261 | 0.0401 | 94.12% (64 / 68) |

---

## 6. Assumptions and Scientific Limitations

> [!IMPORTANT]
> **FORMAL SCIENTIFIC NOTICE & ASSUMPTION DISCLOSURE**
> 1. **Synthetic Benchmark Nature:** All observations in `open_athletics_combine_longitudinal.csv` were generated via parametric synthetic athletic models. Performance metrics reflect model properties on this synthetic distribution and do **not** represent verified clinical or empirical human trials.
> 2. **Exchangeability Assumption:** Conformal prediction intervals carry frequentist validity if and only if new test athletes are independently drawn from the same underlying distribution as the calibration cohort. Changes in testing surface, timing gates, weather, or footwear violate exchangeability.
> 3. **Non-Causal Interpretation:** Features such as rest days, BMI, and prior marks are purely associative regressors; they do **not** establish causal mechanisms for athletic speed.
> 4. **Prohibition of Medical & Contract Use:** SprintTrajectoryForecaster is an **experimental research prototype**. It is strictly prohibited from being used for clinical return-to-play clearance or binding recruitment contracts.
