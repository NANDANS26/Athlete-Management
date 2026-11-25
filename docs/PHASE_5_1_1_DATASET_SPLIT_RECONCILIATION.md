# Phase 5.1.1 — Forensic Dataset & Split Count Reconciliation

**Document ID:** `PHASE-5.1.1-REC-001`  
**Date:** November 25, 2026  
**Auditor:** Independent Principal Statistical & Data Integrity Auditor  
**Repository:** `https://github.com/NANDANS26/Athlete-Management`  
**Branch:** `feature/platform-transformation`  
**Target Artifact:** `backend/ml/data/processed/split_manifest.json`  
**Status:** **PASS (Reconciled & Corrected)**

---

## 1. Executive Summary

A forensic audit of the dataset counts reported in Phase 4, Phase 5, and Phase 5.1 was conducted to resolve discrepancies between narrative claims and the underlying CSV data.

### The Discrepancy Identified:
* **The Narrative Claim:** Previous reports asserted that the dataset comprised *250 athletes with exactly 6 observations per athlete (1,500 observations)*, partitioned into:
  - Training: 175 athletes, 1,050 observations ($175 \times 6 = 1,050$).
  - Validation: 37 athletes, 225 observations ($37 \times 6 = 222 \neq 225$).
  - Test: 38 athletes, 225 observations ($38 \times 6 = 228 \neq 225$).
* **The Mathematical Contradiction:** 175 + 37 + 38 = 250 athletes. If each athlete has exactly 6 trials, the observations would sum to $1,050 + 222 + 228 = 1,500$. Reporting 225 for Validation and 225 for Test while claiming 6 trials per athlete is mathematically impossible.

### Forensic Finding & Resolution:
Inspection of `scripts/generate_open_benchmark_dataset.py` revealed that athletes were **not generated with 6 fixed trials**. The generation script explicitly invoked:
```python
num_trials = random.randint(4, 8)
```
Each athlete has between 4 and 8 trials (mean: 5.98 trials).

* **Actual Raw CSV:** 1,499 rows across 253 athletes (250 benchmark athletes + 3 validation error canary records: `ath_err_0001`, `ath_err_0002`, `ath_err_0003`).
* **Rejected Records:** Exactly 3 rows rejected by Pydantic validation (physiologically impossible sprint time 2.1s, age 12 < 14, height 310cm > 250cm).
* **Actual Clean Processed Dataset:** **1,496 rows** across **250 unique athletes**.
* **Actual Partition Counts:**
  - **Training (70%):** 175 athletes, **1,044 observations**.
  - **Validation (15%):** 37 athletes, **225 observations** (Coincidentally, exactly 225 rows: $37 \times 4 \text{ base} + 77 \text{ additional} = 225$).
  - **Holdout Test (15%):** 38 athletes, **227 observations** ($38 \times 4 \text{ base} + 75 \text{ additional} = 227$).
  - **Total:** $1,044 + 225 + 227 = 1,496$ observations across $175 + 37 + 38 = 250$ athletes.

The entire partition mapping has been exported to a machine-readable manifest:  
`backend/ml/data/processed/split_manifest.json`.

---

## 2. Forensic Audit of Raw, Rejected, and Processed Records

### 2.1 Raw Data Ingestion Audit
* **File Path:** `backend/ml/data/raw/open_athletics_combine_longitudinal.csv`
* **File SHA-256:** `168e7722e7a3da27ce51ec7a3f4e0b622b098accf8e93609661bfac0ca6ace9e`
* **Total Raw Rows:** 1,499
* **Total Raw Athletes:** 253 unique IDs

### 2.2 Preprocessing & Pydantic Schema Validation
The ingestion pipeline (`backend/ml/data/pipeline.py`) validates records against `RawPerformanceRecord`. Exactly three intentional error records were trapped and rejected:

| Row Index | Athlete UUID | Corrupted Attribute | Value | Rejection Reason |
| :---: | :---: | :---: | :---: | :--- |
| **1496** | `ath_err_0001` | `metric_value` | `2.10 s` | Below biological lower bound ($[4.0\text{ s}, 10.0\text{ s}]$) |
| **1497** | `ath_err_0002` | `age` | `12.0 yr` | Below minimum combine age requirement ($\ge 14.0\text{ yr}$) |
| **1498** | `ath_err_0003` | `height_cm` | `310.0 cm` | Above maximum human physiological limit ($\le 250.0\text{ cm}$) |

* **Valid Rows Ingested:** 1,496
* **Duplicates Detected:** 0
* **Missing Observations:** 0

### 2.3 Processed Longitudinal Dataset
* **File Path:** `backend/ml/data/processed/validated_longitudinal_dataset.csv`
* **File SHA-256:** `e30ca7ea3b715e2195fbc990146059d6e491c7a884fa646876c2d82937000ad2`
* **Total Rows:** 1,496
* **Unique Athletes:** 250

---

## 3. Observation Count Distribution per Athlete

The observation count per athlete varies between 4 and 8 trials as shown below:

| Trials per Athlete ($k$) | Number of Athletes | Cumulative Observations | % of Athlete Cohort |
| :---: | :---: | :---: | :---: |
| **4** | 60 | 240 | 24.0% |
| **5** | 43 | 215 | 17.2% |
| **6** | 44 | 264 | 17.6% |
| **7** | 47 | 329 | 18.8% |
| **8** | 56 | 448 | 22.4% |
| **Total** | **250** | **1,496** | **100.0%** |

**Conclusion:** Exactly 44 athletes have 6 trials. The previous claim that all 250 athletes had exactly 6 observations was an unverified heuristic simplification by previous authors.

---

## 4. Reconciled Partition Counts

Using the deterministic random seed (`seed = 42`) in `backend/ml/training/train.py`, the exact split statistics are:

| Partition | Athlete Count | Actual Rows | First Trials ($k=1$) | Subsequent Trials ($k \ge 2$) | Sport Diversity |
| :--- | :---: | :---: | :---: | :---: | :--- |
| **Training (70%)** | 175 | **1,044** | 175 | 869 | Football: 356, Basketball: 265, Track: 193, Soccer: 126, Rugby: 104 |
| **Validation (15%)** | 37 | **225** | 37 | 188 | Soccer: 56, Football: 54, Rugby: 45, Track: 40, Basketball: 30 |
| **Holdout Test (15%)**| 38 | **227** | 38 | 189 | Track: 87, Basketball: 73, Football: 42, Soccer: 17, Rugby: 8 |
| **Total** | **250** | **1,496** | **250** | **1,246** | **100% Accounted For** |

### Trial-Sequence Breakdown per Partition:

| Trial Index ($k$) | Training Rows | Validation Rows | Test Rows | Total Rows |
| :---: | :---: | :---: | :---: | :---: |
| **1** | 175 | 37 | 38 | 250 |
| **2** | 175 | 37 | 38 | 250 |
| **3** | 175 | 37 | 38 | 250 |
| **4** | 175 | 37 | 38 | 250 |
| **5** | 134 | 28 | 28 | 190 |
| **6** | 100 | 23 | 24 | 147 |
| **7** | 72 | 16 | 15 | 103 |
| **8** | 38 | 10 | 8 | 56 |
| **Sum** | **1,044** | **225** | **227** | **1,496** |

---

## 5. Machine-Readable Split Manifest

The complete list of athlete IDs, observation counts per athlete, and demographic breakdowns has been exported to:  
`backend/ml/data/processed/split_manifest.json`

Key metadata summary:
```json
{
  "manifest_version": "1.0.0-phase5.1.1",
  "total_unique_athletes": 250,
  "total_observations": 1496,
  "partitions": {
    "train": { "athlete_count": 175, "observation_count": 1044 },
    "validation": { "athlete_count": 37, "observation_count": 225 },
    "holdout_test": { "athlete_count": 38, "observation_count": 227 }
  }
}
```

---

## 6. Audit Verdict

| Verification Item | Requirement | Status |
| :--- | :--- | :--- |
| **Raw CSV Counts** | Reconcile 1,499 rows across 253 athletes | **PASS** |
| **Rejections Audit** | Trace exactly 3 rejected records to validation errors | **PASS** |
| **Processed Dataset Counts** | Reconcile 1,496 rows across 250 athletes | **PASS** |
| **Partition Row Counts** | Train: 1,044; Val: 225; Test: 227 (Sum: 1,496) | **PASS** |
| **Machine-Readable Manifest** | Export `split_manifest.json` | **PASS** |

**Final Dataset & Split Count Verdict:** **PASS (Reconciled & Corrected)**
