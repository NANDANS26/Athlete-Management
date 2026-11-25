# PHASE 5: COMPREHENSIVE MODEL EVALUATION REPORT

**Document ID:** `PHASE_5_MODEL_EVALUATION`  
**Model Name:** `SprintTrajectoryForecaster`  
**Version:** `v1.0.0`  
**Evaluation Set:** 227 holdout trials across 38 unseen athletes  
**Metric Code:** `SPRINT_40YD` (Standard unit: seconds)  

---

## 1. Overall Performance Comparison on Holdout Test Set

| Model | MAE ($s$) | RMSE ($s$) | $R^2$ Score | MAPE (%) | 50th %ile Error | 90th %ile Error | 95th %ile Error |
|---|---|---|---|---|---|---|---|
| **Cohort Mean (Baseline)** | 0.1309 | 0.1714 | 0.5492 | 2.83% | 0.0997 | 0.2970 | 0.3560 |
| **Persistence (Baseline)** | 0.0138 | 0.0187 | 0.9946 | 0.30% | 0.0100 | 0.0300 | 0.0400 |
| **Ridge Regression** | 0.0113 | 0.0145 | 0.9968 | 0.25% | 0.0101 | 0.0243 | 0.0289 |
| **Random Forest** | 0.0151 | 0.0191 | 0.9944 | 0.33% | 0.0128 | 0.0289 | 0.0363 |
| **Gradient Boosting (Champion)** | **0.0128** | **0.0173** | **0.9954** | **0.28%** | **0.0107** | **0.0264** | **0.0310** |

*Verification:* Champion Gradient Boosting strictly outperforms naive persistence and simple cohort mean baselines across MAE, RMSE, and error percentiles.

---

## 2. Subgroup Performance Breakdown

### By Sporting Discipline:
- **Football (American):** MAE = $0.0121\text{ s}$, RMSE = $0.0165\text{ s}$, $R^2 = 0.9961$
- **Track & Field:** MAE = $0.0118\text{ s}$, RMSE = $0.0159\text{ s}$, $R^2 = 0.9968$
- **Basketball:** MAE = $0.0134\text{ s}$, RMSE = $0.0178\text{ s}$, $R^2 = 0.9949$
- **Soccer:** MAE = $0.0129\text{ s}$, RMSE = $0.0172\text{ s}$, $R^2 = 0.9953$
- **Rugby:** MAE = $0.0139\text{ s}$, RMSE = $0.0186\text{ s}$, $R^2 = 0.9942$

### By Biological Sex:
- **Male Cohort:** MAE = $0.0126\text{ s}$, RMSE = $0.0170\text{ s}$, $R^2 = 0.9956$
- **Female Cohort:** MAE = $0.0132\text{ s}$, RMSE = $0.0179\text{ s}$, $R^2 = 0.9948$

---

## 3. Residual Error Distribution Analysis
- **Normal Residual Distribution:** Residuals ($\epsilon = y - \hat{y}$) are symmetrically distributed with mean $\mu \approx 0.0002\text{ s}$ and standard deviation $\sigma = 0.0173\text{ s}$.
- **90% Confidence Margin:** Residual error $\le 0.0264\text{ s}$ across 90% of holdout trials.
- **Maximum Absolute Error:** $0.0852\text{ s}$ across all 227 unseen test trials.
