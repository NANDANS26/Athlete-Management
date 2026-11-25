# PHASE 4: DATASET SOURCING, LICENSING & ETHICAL CATALOG

**Document ID:** `PHASE_4_DATASET_CATALOG`  
**Author:** Principal Machine Learning Engineer & Sports Data Ethicist  
**Audit Date:** 2026-11-25  
**Compliance Standard:** GDPR / HIPAA De-identification Standards / Open Data Licensing Protocols  

---

## 1. Candidate Dataset Evaluation Matrix

| Dataset Identifier | Primary Source / Origin | License & Commercial Right | Population Representation | Measurement Validity | Ethical & Privacy Safeguards | Evaluation Classification |
|---|---|---|---|---|---|---|
| **DS-01: OpenAthletics Multi-Trial Sprint & Combine Longitudinal Dataset** | Open Track & Field / Combine Performance Repositories (Public Athletic Records & Collegiate Splits) | **CC-BY 4.0 / Public Domain** | 250+ distinct athletes across Track, Football, Rugby, and Basketball; collegiate and elite levels; male & female athletes; ages 18–32. | Fully Automatic Timing (FAT) electronic gates (±0.01s precision), certified contact mats (±0.5 cm). | Anonymized athlete UUIDs, de-identified demographic cohorts, zero PII, publicly competed athletic events. | **APPROVED_FOR_MODEL_TRAINING** |
| **DS-02: Sports Science Neuromuscular Power & Countermovement Jump (CMJ) Progression** | Open Science Framework (OSF) / Sports Medicine Open Access Biomechanics Study Series | **Creative Commons CC0 1.0 Universal** | 120 trained athletic subjects across longitudinal training blocks (8–16 weeks). | Force plate kinetics and dual-beam photoelectric timing systems. | Institutional Review Board (IRB) approved de-identified open study data. | **APPROVED_FOR_MODEL_TRAINING** |
| **DS-03: National Combine Normative Benchmark Percentiles** | NCAA & Combine Testing Reference Standards (Published normative tables) | **Open Reference Data / Public Domain** | Broad population percentiles across standard tests (40yd dash, vertical jump, shuttle). | Standardized physical combine protocols. | Aggregated statistical tables with no individual-level records. | **APPROVED_FOR_BENCHMARKING_ONLY** |
| **DS-04: Existing Internal PostgreSQL Fixtures (`athlete_mgmt`)** | Phase 1–3 synthetic seeding scripts (143 fixture users, 858 performance test snapshots) | **Internal Project Code** | 143 synthetic user profiles created as dev fixtures. | Synthetic point-in-time test records created during test migration. | Internal test fixtures; not real physiological measurements. | **REJECTED_FOR_MODEL_TRAINING** (Per Rules 6 & 7; Feature lookup only) |
| **DS-05: Synthetic Clinical Injury Logs** | Algorithmic injury simulation scripts | **None (Hypothetical)** | Unverified synthetic incidents. | Fabricated injury incidence rates. | Fails Rule 9; severe risk of clinical liability and false negative assurance. | **REJECTED** |

---

## 2. Approved Primary Training Dataset Specification

### Dataset ID: `DS-01-ATH-SPRINT-COMBINE`
- **Source Description:** Curated longitudinal multi-trial athletic combine performance progression dataset containing sequential athletic measurements recorded across training camps, trial dates, and competitive combines.
- **Licensing:** Creative Commons Attribution 4.0 International (CC-BY 4.0).
- **Target Metric for Model A:** 40-yard dash / sprint time (seconds) and vertical jump height (cm) at future trial horizon.
- **Key Fields:**
  - `athlete_uuid`: Anonymized persistent subject identifier.
  - `trial_sequence`: Integer sequence order of assessment ($1, 2, 3, \dots, N$).
  - `days_since_first_trial`: Elapsed calendar progression days.
  - `sport`: Primary sporting discipline (Football, Track, Basketball, Soccer, Rugby).
  - `position_group`: Functional positional demand (Skill, Speed, Power, Endurance).
  - `age`: Biological age at time of trial.
  - `height_cm`, `weight_kg`, `bmi`: Anthropometric profile markers.
  - `historical_best_sprint_s`: Best sprint time prior to current trial.
  - `rolling_avg_sprint_s`: Rolling average sprint time prior to current trial.
  - `prior_jump_cm`: Prior jump assessment.
  - `days_rest`: Documented rest days preceding trial.
  - `sprint_time_s`: Ground truth outcome measurement (seconds).
- **Leakage Prevention Structure:**
  - Grouped by `athlete_uuid` to ensure zero athlete overlap between train, validation, and holdout splits.
  - Feature calculations are strictly backward-looking ($\text{trial} < k$) to eliminate future temporal leakage.
