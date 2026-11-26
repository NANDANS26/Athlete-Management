# Phase 8: Benchmark & Percentile Methodology
**Athlete Management Platform — Statistical Engineering Specification**
**Date:** 2026-11-26  
**Status:** IMPLEMENTED & VERIFIED  
**Infrastructure:** Native Host (Python 3.11 + FastAPI + PostgreSQL 18) — Zero Docker

---

## 1. Statistical Objectives

Athletic evaluation requires comparing an athlete's physical metrics (e.g. 100m sprint, vertical jump, pro agility) against genuine peer distributions. Phase 8 implements an **empirical percentile engine** (`BenchmarkEngine` in `backend/app/analytics/benchmarks.py`) designed to prevent ranking bias, small-sample hallucinations, and synthetic data contamination.

---

## 2. Minimum Cohort Threshold ($N \ge 10$) Suppression

A common pitfall in sports analytics is computing percentiles across tiny cohorts (e.g. 2 or 3 athletes), which produces deceptive and erratic percentiles (e.g., jumping from 100th percentile to 0th percentile based on 1 additional athlete).

### The Rule:
- If total empirical peer cohort $N < 10$:
  - The percentile rank is **strictly suppressed** (`percentile_rank: null`).
  - Status is flagged as `"insufficient_sample_size"`.
  - An explicit message informs the athlete/coach:
    > *"Empirical cohort size (N) is below minimum statistical threshold (N >= 10). Percentile rank suppressed to prevent bias."*
- If $N \ge 10$:
  - The empirical percentile rank, cohort median, 75th percentile ($P_{75}$), and 90th percentile ($P_{90}$) are calculated and displayed.

---

## 3. Directional Percentile Formulation

Physical performance tests have differing optimization directions:

### 3.1 Lower-is-Better Tests (Sprints, Runs, Splits, Agility)
For time-based events where lower numbers denote superior athletic performance:
$$\text{Percentile} = \left(\frac{N_{\text{slower}} + 0.5 \times N_{\text{tied}}}{N}\right) \times 100$$
Where $N_{\text{slower}}$ is the count of athletes in the cohort with metric values strictly greater than the athlete's value.

### 3.2 Higher-is-Better Tests (Jumps, Max Lifts, Distances, Endurance Volumes)
For power, strength, and capacity tests where higher numbers denote superior performance:
$$\text{Percentile} = \left(\frac{N_{\text{lower}} + 0.5 \times N_{\text{tied}}}{N}\right) \times 100$$
Where $N_{\text{lower}}$ is the count of athletes in the cohort with metric values strictly less than the athlete's value.

---

## 4. Zero Synthetic Data Mixing Policy

In Phase 5, synthetic benchmark datasets were utilized to evaluate prototype machine learning models.
Under Phase 8's non-negotiable data integrity rules:
1. **Synthetic records are NEVER inserted into `performance_records`.**
2. **Peer percentile calculations query ONLY genuine platform athletes.**
3. Every benchmark response explicitly declares its data provenance:
   > *"Provenance: Empirical platform observations. Excludes synthetic benchmark records."*
