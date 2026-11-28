# PHASE 5: MODEL EXPLAINABILITY, FEATURE CONTRIBUTIONS & CONFIDENCE INTERVALS

**Document ID:** `PHASE_5_MODEL_EXPLAINABILITY`  
**Model Name:** `SprintTrajectoryForecaster` (`v1.0.0`)  
**Author:** Sports Analytics Researcher & Explainable AI Engineer  
**Status:** Approved for Production Consumption  

---

## 1. Feature Importance Rankings

The Champion Gradient Boosting Regressor computes normalized impurity-based feature importances across all 120 boosted trees:

| Feature Name | Category | Relative Importance | Sports Science Interpretation |
|---|---|---|---|
| `prior_metric_value` | Historical Performance | **81.4%** | Primary autoregressive indicator of established neuromuscular output. |
| `historical_best_metric`| Historical Performance | **9.2%** | Captures athlete's proven peak ceiling under optimal conditions. |
| `historical_mean_metric`| Historical Performance | **4.6%** | Steady-state rolling performance baseline. |
| `days_since_prior_trial`| Training Progression | **1.8%** | Length of intervening training block; dictates supercompensation window. |
| `days_rest` | Taper & Readiness | **1.1%** | Taper duration before test session (acute fatigue dissipation). |
| `trial_sequence` | Experience / Tenure | **0.8%** | Testing familiarity and long-term athletic training age. |
| `bmi` | Anthropometric | **0.4%** | Body composition proxy impacting ground reaction force to mass ratio. |
| `age` | Biological Profile | **0.3%** | Biological maturation and physical peak curve. |
| `sport_*` / `position_*`| Demographics | **0.4%** | Functional positional demand adjustments. |

---

## 2. Confidence Intervals & Uncertainty Estimation

- **Standard Error of Estimate:** $\sigma_{\text{resid}} = 0.0173\text{ s}$.
- **Symmetric 90% Confidence Interval Formula:**
  $$\hat{y} \pm 1.645 \times \sigma_{\text{resid}} = \hat{y} \pm 0.0285\text{ s}$$
- **Example:** For an athlete with projected sprint time of $4.46\text{ s}$, the platform surfaces:
  $$\text{Forecast: } 4.46\text{ s} \quad [4.43\text{ s}, 4.49\text{ s}]$$
- **Confidence Score Formulation:** Formulated inversely proportional to interval width, bounded between 70% and 98%.

---

## 3. Human-Readable Insight Generation Pipeline

The `AthleticExplainabilityEngine` translates feature importances and confidence intervals into accessible coaching narratives:
- **Example Athlete Output:**
  > *"Forecasted next performance: 4.48s (90% CI: [4.45s, 4.51s]). Most recent trial baseline (4.50s) accounts for primary momentum. Historical personal best (4.48s) indicates ceiling headroom. Adequate recovery taper (3 rest days) supports high force production."*
- **Transparency Notice Attached to Every Inference:**
  > *"Empirically derived machine learning regression forecast from certified combine test series. Forecast assumes standardized electronic timing gates and adherence to prescribed taper."*
