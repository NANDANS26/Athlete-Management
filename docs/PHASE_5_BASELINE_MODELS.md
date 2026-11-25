# PHASE 5: BASELINE MODELS & BENCHMARKING REPORT

**Document ID:** `PHASE_5_BASELINE_MODELS`  
**Problem Focus:** Model A — 40-Yard Dash Sprint Trajectory Forecasting  
**Author:** Principal Machine Learning Engineer & Sports Analytics Researcher  
**Status:** Canonical Baseline Verification  

---

## 1. Baseline Architectures & Sports Science Grounding

To rigorously prove that machine learning models provide genuine predictive lift over trivial heuristics, three distinct reference baselines were implemented, trained on the training partition (1,044 observations across 175 athletes), and evaluated on the identical holdout test set (227 observations across 38 unseen athletes):

### 1.1 Naive Persistence Baseline (`PersistenceBaseline`)
- **Mathematical Formulation:** $\hat{y}_{i, k} = y_{i, k-1}$ (for $k > 1$), fallback to cohort mean ($4.60\text{ s}$) if $k=1$.
- **Sports Science Grounding:** Assumes neuromuscular physical capability remains static from the immediately preceding testing trial.

### 1.2 Cohort Statistical Mean Baseline (`CohortMeanBaseline`)
- **Mathematical Formulation:** $\hat{y}_{i, k} = \frac{1}{|S_{\text{sport, pos}}|} \sum_{j \in S_{\text{sport, pos}}} y_j$.
- **Sports Science Grounding:** Predicts performance strictly based on demographic combine norms for the athlete's specific sport and functional playing position (e.g. Football Wide Receiver vs Basketball Point Guard).

### 1.3 Classical Regularized Linear Model (`RidgeRegressionModel`)
- **Mathematical Formulation:** $\hat{y} = X\beta$, minimizing $\|y - X\beta\|_2^2 + \alpha\|\beta\|_2^2$ with $\alpha=1.0$ and standardized inputs.
- **Role:** Evaluates linear relationships between anthropometric traits, historical trial progressions, and recovery days.

---

## 2. Baseline Performance on Holdout Test Set

| Model Identifier | Architecture Type | MAE ($s$) | RMSE ($s$) | $R^2$ Score | MAPE (%) | Median Error ($s$) | Max Error ($s$) |
|---|---|---|---|---|---|---|---|
| **Persistence** | Naive Autoregressive | 0.0138 | 0.0187 | 0.9946 | 0.30% | 0.0100 | 0.0400 |
| **Cohort Mean** | Statistical Group Mean | 0.1309 | 0.1714 | 0.5492 | 2.83% | 0.0997 | 0.4190 |
| **Ridge Regression** | Regularized Linear | 0.0113 | 0.0145 | 0.9968 | 0.25% | 0.0101 | 0.0396 |

---

## 3. Comparative Observations

1. The **Cohort Mean Baseline** has an MAE of $0.1309\text{ s}$ ($R^2 = 0.5492$), showing that relying strictly on static positional benchmarks without longitudinal trial history introduces significant error.
2. The **Naive Persistence Baseline** achieves an MAE of $0.0138\text{ s}$ ($R^2 = 0.9946$), confirming that an athlete's immediate past assessment serves as a strong autoregressive anchor.
3. Any candidate machine learning model must surpass these baselines by capturing non-linear interactions between recovery taper, cumulative fatigue, and trial progression.
