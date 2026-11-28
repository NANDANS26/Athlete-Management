# PHASE 4: CANDIDATE ML PROBLEM DEFINITIONS & SELECTION

**Document ID:** `PHASE_4_ML_PROBLEM_DEFINITIONS`  
**Author:** Principal Machine Learning Engineer & Sports Analytics Researcher  
**Status:** Approved for Implementation  
**Target Phase:** Phase 4 (Readiness) & Phase 5 (Model Development & Integration)

---

## 1. Candidate Problem Formulations

### Candidate 1 — Model A: Athletic Performance Trajectory & Metric Forecasting
- **Task Formulation:** Supervised tabular/time-series regression.
- **Target Variable:** Future performance test metric value $\hat{y}_{i, t+\Delta t}$ (e.g., Sprint 40-yard dash time in seconds, or Vertical Jump height in cm) at future test horizon $t+\Delta t$.
- **Input Features ($X$):**
  - Athlete Profile: Sport, playing position, biological age/age category, height, weight, BMI, baseline experience years.
  - Historical Baseline Metrics: Athlete's expanding/rolling mean performance, best previous metric (personal record), metric variance across prior trials.
  - Longitudinal Progression: Recent rate of change ($\Delta y / \Delta t$), days since prior assessment, trial sequence index.
  - Workload Context: Prior session volume, days of recovery since last maximum-effort trial.
- **Minimum Data Requirement:** At least 3 historical observation sessions per athlete across at least 50 distinct athletes.
- **Scientific Validity & Grounding:** Grounded in sports science principles of neuromuscular adaptation, power law of practice (Newell & Rosenbloom), and supercompensation. Objective timing gates and standardized jump mats provide high signal-to-noise ratio.
- **Data Leakage Safeguards:** Strict chronological cutoff; features computed strictly on observations $t_j < t_{\text{eval}}$. Athlete-level group partitioning ensures no athlete overlap between training, validation, and holdout test sets.

---

### Candidate 2 — Model B: Training Load & Readiness State Classification
- **Task Formulation:** Ordinal classification / Multi-class classification.
- **Target Variable:** Readiness State $R \in \{\text{Fatigued}, \text{Optimal}, \text{Overreached}\}$ or Recommended Workload Adjustment $\Delta W \in \{-1, 0, +1\}$.
- **Input Features ($X$):**
  - Workload Ratios: Acute:Chronic Workload Ratio (ACWR) calculated over 7-day acute vs 28-day chronic windows (Gabbett framework).
  - Subjective & Physiological Markers: Session Rating of Perceived Exertion (sRPE $\times$ duration in minutes, Foster method), resting heart rate deviations from baseline, sleep duration.
  - Temporal Frequency: Daily consecutive logs over rolling 14-day windows.
- **Minimum Data Requirement:** Daily consecutive logs (minimum 14 consecutive days) across $\ge 30$ athletes with verified readiness or exertion markers.
- **Scientific Validity:** Grounded in Banister's impulse-response fitness-fatigue model and Foster's session-RPE method.
- **Feasibility Assessment:** Highly valuable for in-season monitoring; requires continuous high-frequency daily tracking. In the current internal database, zero training sessions or recovery logs exist.

---

### Candidate 3 — Model C: Injury Risk Screening (Research Grade Only)
- **Task Formulation:** Cost-sensitive binary classification under extreme class imbalance.
- **Target Variable:** Non-contact soft-tissue injury event $I_{i, [t, t+7]} \in \{0, 1\}$ within a forward 7-day observation window.
- **Input Features ($X$):**
  - Acute workload spikes ($\text{ACWR} > 1.5$), cumulative 3-week fatigue index, prior injury history flag, sudden spikes in high-speed running volume.
- **Minimum Data Requirement:** At least 100 medically verified, clinician-coded non-contact injury incidents paired with longitudinal daily training monitoring leading up to the event.
- **Scientific Validity & Ethical Reality:**
  - **Critical Warning:** Machine learning models for sports injury prediction consistently suffer from low precision and high false-positive rates due to the stochastic nature of injuries (Bahr, 2016; Gabbett, 2020).
  - **Rule 9 & Ethics:** Rule 9 strictly prohibits manufacturing synthetic injury labels. Operating an unverified injury prediction model creates severe liability and false senses of security.
- **Feasibility Assessment:** Currently **BLOCKED for production clinical deployment**. Sourcing authenticated clinical injury data requires ethics committee / IRB clearance not available for commercial production fixtures.

---

## 2. Comparative Evaluation & Candidate Ranking Matrix

| Evaluation Dimension | Weight | Model A: Performance Forecasting | Model B: Load & Readiness | Model C: Injury Risk Screening |
|---|---|---|---|---|
| **1. Data Availability & Feasibility** | 25% | **5 / 5** (Abundant open athletic combine & track datasets) | **3 / 5** (Requires daily longitudinal sRPE streams) | **1 / 5** (Clinically verified injury logs scarce/restricted) |
| **2. Label Quality & Ground Truth** | 20% | **5 / 5** (Objective metric: seconds / cm from timing systems) | **3 / 5** (Partially subjective RPE, self-reported fatigue) | **2 / 5** (High noise, uncertain non-contact etiology) |
| **3. Scientific Validity** | 15% | **5 / 5** (Supercompensation & athletic progression kinetics) | **4 / 5** (Banister / Foster models well-established) | **2 / 5** (Severe epidemiological skepticism in sports science) |
| **4. Low Risk of Leakage / Confounding** | 15% | **4 / 5** (Clean chronological cutoff and athlete grouping) | **3 / 5** (Autoregressive correlation between daily states) | **2 / 5** (Severe survivor bias and retrospective confounders) |
| **5. Practical Value to Coaches & Athletes** | 15% | **5 / 5** (Direct talent scouting, milestone goal projection) | **4 / 5** (Actionable training load adjustment) | **4 / 5** (High interest, but dangerous if inaccurate) |
| **6. Ethical, Clinical & Legal Safety** | 10% | **5 / 5** (Zero medical diagnostic claims) | **4 / 5** (Safe training guidance) | **1 / 5** (Medical device risk, liability, false reassurance) |
| **Weighted Score** | 100% | **4.85 / 5.00** | **3.45 / 5.00** | **1.70 / 5.00** |

---

## 3. Formal Model Selection Verdict

### **PRIMARY SELECTED MODEL: Model A — Athletic Performance Trajectory & Metric Forecasting**
- **Decision:** Model A is formally selected as the primary machine learning model for development, evaluation, registration, and platform integration in Phase 4 and Phase 5.
- **Rationale:**
  1. Complete compliance with Non-Negotiable Rules 6, 7, 8, 9, 10, 11, and 12.
  2. Ground-truth labels are verifiable continuous physical measurements (e.g., Sprint 40-yard dash time in seconds, Vertical Jump height in cm).
  3. Clean temporal order and athlete-level grouping prevent data leakage.
  4. Provides immediate, verifiable value for athlete progression tracking and recruiter talent scouting.

### **STATUS OF CANDIDATE 2 (Model B):** Secondary feature research candidate for load analysis.
### **STATUS OF CANDIDATE 3 (Model C):** Explicitly marked **BLOCKED FOR MODEL TRAINING** due to lack of IRB-cleared clinical incident datasets, adhering strictly to Rule 9 and Rule 11.
