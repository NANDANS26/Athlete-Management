# PHASE 5.1.3 — MODEL METRIC RECONCILIATION & BOOTSTRAP UNCERTAINTY REPORT

## 1. Executive Summary

This forensic evaluation reconciles the apparent discrepancy between the previously reported persistence repeat-trial MAE of $\approx 0.0166\text{ s}$ and the newer Phase 5.1.2 reported metric of $0.0252\text{ s}$.

### Key Finding:
- **The difference is entirely an artifact of evaluation scope (blended overall vs. repeat-subset):**
  - **$0.0166\text{ s}$**: The Mean Absolute Error of Persistence evaluated **strictly on repeat trials** ($k \ge 2$, $n=189$ rows).
  - **$0.0677\text{ s}$**: The Mean Absolute Error of Gradient Boosting evaluated **strictly on cold-start trials** ($k=1$, $n=38$ rows).
  - **$0.0252\text{ s}$**: The **blended overall MAE** of the Dual-Path system across the entire holdout test set ($n=227$ rows, all trials $k \in [1, 8]$):
    $$\text{Blended MAE} = \frac{38 \times 0.0677\text{ s} + 189 \times 0.0166\text{ s}}{227} = \frac{2.5726 + 3.1374}{227} = 0.02515\text{ s} \approx 0.0252\text{ s}$$
- There was zero change in the underlying dataset, athlete population, or observation filtering between Phase 5.1.1 and Phase 5.1.2.

---

## 2. Reconciled Performance on Identical Test Observations ($n=227$, 38 Athletes)

All candidate models were re-evaluated on identical observations from the holdout test partition. To account for longitudinal clustering within athletes, **2,000 athlete-level block bootstrap iterations** were executed to construct empirical $95\%$ confidence intervals.

### 2.1 Entire Holdout Test Set ($n=227$ observations, 38 athletes)
```
+------------------------------------+------------+--------------------------+------------+--------------------------+---------+
| Candidate Strategy                 | MAE (s)    | 95% Bootstrap CI (MAE)   | RMSE (s)   | 95% Bootstrap CI (RMSE)  | R²      |
+------------------------------------+------------+--------------------------+------------+--------------------------+---------+
| Gradient Boosting (Tree Only)      | 0.0256     | [0.0215 s, 0.0297 s]     | 0.0404     | [0.0340 s, 0.0474 s]     | 0.9749  |
| Persistence (Cohort Fallback k=1)  | 0.0354     | [0.0298 s, 0.0418 s]     | 0.0726     | [0.0566 s, 0.0880 s]     | 0.9192  |
| Dual-Path Champion (v1.2.0)        | 0.0252     | [0.0225 s, 0.0282 s]     | 0.0396     | [0.0339 s, 0.0466 s]     | 0.9758  |
+------------------------------------+------------+--------------------------+------------+--------------------------+---------+
```

### 2.2 Cold-Start Trials Only ($k=1$, $n=38$ observations, 38 athletes)
```
+------------------------------------+------------+--------------------------+------------+--------------------------+
| Candidate Strategy                 | MAE (s)    | 95% Bootstrap CI (MAE)   | RMSE (s)   | 95% Bootstrap CI (RMSE)  |
+------------------------------------+------------+--------------------------+------------+--------------------------+
| Gradient Boosting (Tree Path)      | 0.0675     | [0.0512 s, 0.0847 s]     | 0.0850     | [0.0679 s, 0.1019 s]     |
| Persistence (Cohort Fallback)      | 0.1292     | [0.0939 s, 0.1682 s]     | 0.1724     | [0.1311 s, 0.2147 s]     |
| Dual-Path Champion (v1.2.0)        | 0.0675     | [0.0512 s, 0.0847 s]     | 0.0850     | [0.0679 s, 0.1019 s]     |
+------------------------------------+------------+--------------------------+------------+--------------------------+
```
*Finding*: On cold-start trials, the demographic Tree model significantly outperforms the population cohort mean baseline (MAE difference $\Delta = -0.0617\text{ s}$, non-overlapping 95% CIs).

### 2.3 Repeat Combine Trials Only ($k \ge 2$, $n=189$ observations, 38 athletes)
```
+------------------------------------+------------+--------------------------+------------+--------------------------+
| Candidate Strategy                 | MAE (s)    | 95% Bootstrap CI (MAE)   | RMSE (s)   | 95% Bootstrap CI (RMSE)  |
+------------------------------------+------------+--------------------------+------------+--------------------------+
| Gradient Boosting (Tree Path)      | 0.0171     | [0.0142 s, 0.0205 s]     | 0.0222     | [0.0176 s, 0.0270 s]     |
| Persistence (Autoregressive Path)  | 0.0166     | [0.0153 s, 0.0181 s]     | 0.0205     | [0.0191 s, 0.0219 s]     |
| Dual-Path Champion (v1.2.0)        | 0.0166     | [0.0153 s, 0.0181 s]     | 0.0205     | [0.0191 s, 0.0219 s]     |
+------------------------------------+------------+--------------------------+------------+--------------------------+
```
*Finding*: On repeat trials, Persistence and Gradient Boosting exhibit **overlapping 95% bootstrap confidence intervals**. While Persistence achieves a slightly lower point MAE ($0.0166\text{ s}$ vs. $0.0171\text{ s}$) and narrower confidence bound [$0.0153\text{ s}, 0.0181\text{ s}$], the difference ($\approx 0.5\text{ ms}$) is within the margin of error. However, Persistence possesses zero parameter complexity, eliminates over-fitting risk, and tightens the calibrated conformal margin from $\pm 0.0448\text{ s}$ to $\pm 0.0300\text{ s}$.

---

## 3. Residual Error Quantile Comparison

```
+----------------------------------+---------+---------+---------+---------+---------+
| Partition / Strategy             | P50 (s) | P90 (s) | P95 (s) | Max (s) | Mean (s)|
+----------------------------------+---------+---------+---------+---------+---------+
| Dual-Path Overall (n=227)        | 0.0200  | 0.0414  | 0.1015  | 0.2208  | 0.0252  |
| Dual-Path k=1 Cold Start (n=38)  | 0.0593  | 0.1314  | 0.1585  | 0.2208  | 0.0677  |
| Dual-Path k>=2 Repeat (n=189)    | 0.0100  | 0.0300  | 0.0300  | 0.0400  | 0.0166  |
+----------------------------------+---------+---------+---------+---------+---------+
```

---

## 4. Audit Verdict & Uncertainty Framing

**Classification: VERIFIED**
- The relationship between $0.0166\text{ s}$ (repeat subset) and $0.0252\text{ s}$ (blended overall) is mathematically reconciled and verified.
- Claims of statistical superiority for persistence over tree models on repeat trials must be qualified: the models are statistically equivalent in predictive accuracy, but Persistence is chosen due to parsimony, zero variance, and tighter conformal intervals.
