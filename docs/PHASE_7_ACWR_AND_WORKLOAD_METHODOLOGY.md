# Phase 7: Acute:Chronic Workload Ratio (ACWR) Methodology
**Athlete Management Platform — Sports Analytics Technical Specification**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Infrastructure:** Native Host (Python 3.11 + FastAPI + PostgreSQL 18) — Zero Docker

---

## 1. Scientific Background & Purpose

The **Acute:Chronic Workload Ratio (ACWR)** (based on the work of Gabbett et al.) is an established sports science monitoring heuristic designed to quantify an athlete's recent fatigue relative to their historical fitness base.

In the Athlete Management Platform, ACWR serves as an **operational training load indicator** to help coaches and athletes manage training volume, avoid sudden workload spikes, and structure recovery weeks.

---

## 2. Mathematical Formulation

Workload is calculated longitudinally over a 28-day rolling observation window anchored to the evaluation date:

### 2.1 Daily Training Load ($L_d$)
For each calendar day $d$, the daily training load is the sum of session training loads:
$$L_d = \sum_{i \in \text{Activities}_d} \text{Load}_i$$

Where session $\text{Load}_i$ is derived from:
- Provider training load (e.g. Strava Suffer Score / TRIMP), or
- Heart-rate weighted TRIMP: $\text{Duration (min)} \times \left(\frac{\text{HR}_{\text{avg}}}{\text{HR}_{\text{max}}}\right) \times 1.5$, or
- Duration-based baseline: $\text{Duration (min)} \times 1.0$.

### 2.2 Acute Workload (7-Day Rolling Sum)
Acute load represents fatigue accumulated over the most recent 7 days:
$$\text{Acute Load} = \sum_{d=0}^{6} L_{t - d}$$

### 2.3 Chronic Workload (28-Day Weekly Average)
Chronic load represents the athlete's structural fitness baseline established over the full 28-day window, normalized to a weekly rate:
$$\text{Chronic Baseline} = \frac{1}{4} \sum_{d=0}^{27} L_{t - d}$$

### 2.4 ACWR Ratio
$$\text{ACWR} = \frac{\text{Acute Load}}{\text{Chronic Baseline}}$$

---

## 3. Operational Risk Bands & Heuristic Thresholds

The ratio is categorized into four deterministic reference bands:

| ACWR Band | Range | Physiological Meaning | Operational Recommendation |
| :--- | :--- | :--- | :--- |
| **Low / Deload** | $< 0.80$ | Relative undertraining or intentional taper | Suitable for recovery or active deload; prolonged periods indicate fitness loss. |
| **Optimal** | $0.80 - 1.30$ | Workload sweet spot | Training volume matches fitness capacity; progressive overload is sustainable. |
| **Elevated** | $1.30 - 1.50$ | Accelerated volume accumulation | Monitor fatigue and recovery; avoid consecutive high-intensity days. |
| **High Spike** | $> 1.50$ | Severe acute workload spike | High fatigue relative to baseline; schedule active recovery and avoid further volume increases. |

---

## 4. Zero vs Missing Data Handling

A critical requirement in longitudinal sports analytics is distinguishing between **zero training load** and **missing telemetry**:
- **Zero Workload Days:** Days with active wearable connections but zero recorded activities represent valid rest/recovery days ($L_d = 0.0$).
- **Missing Telemetry Window:** If an athlete has fewer than 7 recorded activities across the 28-day window or has never synced wearable data, the engine returns `status = "insufficient_data"` with an informative message rather than calculating a mathematically distorted ratio.

---

## 5. Non-Diagnostic Operational Guidance Disclaimer

In strict accordance with sports science ethics, medical software compliance, and application safety rules, every response containing ACWR metrics includes the mandatory non-diagnostic disclaimer:

> **Operational Guidance Disclaimer:**  
> Acute:Chronic Workload Ratio (ACWR) is an operational training load monitoring indicator. It is NOT a clinical diagnostic tool, medical injury prediction, or medical clearance for return-to-play. Reference bands represent training load monitoring heuristics only.
