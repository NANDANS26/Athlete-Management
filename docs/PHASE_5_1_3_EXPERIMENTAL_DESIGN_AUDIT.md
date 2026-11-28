# PHASE 5.1.3 — EXPERIMENTAL DESIGN & DATA SPLIT AUDIT REPORT

## 1. Executive Summary & Audit Classification

During Phase 5.1.3, an independent experimental design audit was conducted on the partition architecture of the `SprintTrajectoryForecaster` training pipeline (`backend/ml/training/train.py`).

### Classification: **BLOCKED** (Independent Model Selection Cohort Absent)
- The existing codebase employs a 3-way partition (`70/15/15`):
  1. Train (Fitting): 175 athletes (1,044 observations)
  2. Validation: 37 athletes (225 observations)
  3. Holdout Test: 38 athletes (227 observations)
- **Forensic Finding**: The 15% validation cohort was **double-dipped**. It was first used for model comparison and champion selection (Gradient Boosting vs Random Forest, Ridge, Cohort Mean, Persistence), and then **reused as the calibration cohort** to compute conformal quantiles ($q_{k1}, q_{ksub}, q_{\text{traj}}$).
- Under strict statistical machine learning standards, a genuinely independent model-selection cohort did **not** exist in Phase 5.1.2.
- In accordance with audit instructions, this criterion is officially marked **BLOCKED**.

---

## 2. Current 3-Way Cohort Architecture Analysis

```mermaid
graph TD
    Dataset[Processed Dataset: 250 Athletes, 1496 Rows] --> Partition[Athlete Partition Seed 42]
    Partition --> Train[Train Cohort: 175 Athletes, 1044 Rows]
    Partition --> Val[Validation Cohort: 37 Athletes, 225 Rows]
    Partition --> Test[Holdout Test: 38 Athletes, 227 Rows]
    
    Train --> Fit[Model Fitting Stage]
    Val --> Sel[Model Selection Stage]
    Val -.->|DOUBLE DIPPED REUSE| Calib[Conformal Calibration Stage]
    Test --> Eval[Final Unseen Evaluation Stage]
```

### Pairwise Athlete Overlap Matrix (Current 3-Way Architecture)
```
+--------------------+----------------+-------------------+--------------------+-------------------+
| Cohort             | Fitting (175)  | Selection (37)    | Calibration (37)   | Test (38)         |
+--------------------+----------------+-------------------+--------------------+-------------------+
| Fitting (Train)    | 175 (100%)     | 0 (0%)            | 0 (0%)             | 0 (0%)            |
| Selection (Val)    | 0 (0%)         | 37 (100%)         | 37 (100% OVERLAP)  | 0 (0%)            |
| Calibration (Val)  | 0 (0%)         | 37 (100% OVERLAP) | 37 (100%)          | 0 (0%)            |
| Holdout Test       | 0 (0%)         | 0 (0%)            | 0 (0%)             | 38 (100%)         |
+--------------------+----------------+-------------------+--------------------+-------------------+
```

---

## 3. Cohort Profiles (Current 3-Way Architecture)

### 3.1 Model Fitting Cohort (`df_train`)
- **Athletes**: 175 (70.0%)
- **Observations**: 1,044 (69.8%)
- **Sports**: Football: 356, Basketball: 265, Track & Field: 193, Soccer: 126, Rugby: 104
- **Gender**: Male: 818 (78.35%), Female: 226 (21.65%)
- **Trial Sequence**: $k=1$: 175, $k=2$: 175, $k=3$: 175, $k=4$: 175, $k=5$: 134, $k=6$: 100, $k=7$: 72, $k=8$: 38

### 3.2 Model Selection Cohort (`df_val`)
- **Athletes**: 37 (14.8%)
- **Observations**: 225 (15.0%)
- **Sports**: Soccer: 56, Football: 54, Rugby: 45, Track & Field: 40, Basketball: 30
- **Gender**: Male: 173 (76.89%), Female: 52 (23.11%)
- **Trial Sequence**: $k=1$: 37, $k=2$: 37, $k=3$: 37, $k=4$: 37, $k=5$: 28, $k=6$: 24, $k=7$: 17, $k=8$: 8

### 3.3 Conformal Calibration Cohort (`df_val` - Identical to 3.2)
- Reuses the 37 validation athletes and 225 observations identically.

### 3.4 Holdout Test Cohort (`df_test`)
- **Athletes**: 38 (15.2%)
- **Observations**: 227 (15.2%)
- **Sports**: Track & Field: 87, Basketball: 73, Football: 42, Soccer: 17, Rugby: 8
- **Gender**: Male: 159 (70.04%), Female: 68 (29.96%)
- **Trial Sequence**: $k=1$: 38, $k=2$: 38, $k=3$: 38, $k=4$: 38, $k=5$: 28, $k=6$: 24, $k=7$: 15, $k=8$: 8

---

## 4. Proposed 4-Way Athlete-Disjoint Experimental Design

To eliminate validation double-dipping while preserving total athlete isolation and avoiding tuning against the test set, we propose a formal **4-Way Athlete-Disjoint Split (55% / 15% / 15% / 15%)**:

```mermaid
graph TD
    Dataset[Dataset: 250 Athletes, 1496 Rows] --> P4[Athlete-Level Permutation Seed 42]
    P4 --> C1[1. Model Fitting: 137 Athletes, 817 Rows - 54.8%]
    P4 --> C2[2. Model Selection: 37 Athletes, 219 Rows - 14.8%]
    P4 --> C3[3. Conformal Calibration: 37 Athletes, 225 Rows - 14.8%]
    P4 --> C4[4. Final Holdout Test: 39 Athletes, 235 Rows - 15.6%]
    
    C1 --> M1[Fit Candidate Models]
    C2 --> M2[Select Champion Model]
    C3 --> M3[Calibrate Conformal Margins]
    C4 --> M4[Final Independent Evaluation]
```

### Proposed 4-Way Cohort Specifications

```
+--------------------------+----------+---------------+----------------+-------------------------------------------------+
| Proposed Cohort          | Target % | Athlete Count | Observation Ct | Purpose                                         |
+--------------------------+----------+---------------+----------------+-------------------------------------------------+
| 1. Model Fitting (Train) | 55%      | 137           | 817            | Train candidate models (GB, RF, Ridge)          |
| 2. Model Selection (Val) | 15%      | 37            | 219            | Compare models & select champion architecture   |
| 3. Conformal Calibration | 15%      | 37            | 225            | Compute finite-sample quantiles q_k1, q_ksub    |
| 4. Final Holdout Test    | 15%      | 39            | 235            | Evaluate final accuracy & empirical coverage    |
+--------------------------+----------+---------------+----------------+-------------------------------------------------+
```

### Pairwise Disjointness Verification (Proposed 4-Way)
- $\text{Fitting} \cap \text{Selection} = \emptyset$
- $\text{Fitting} \cap \text{Calibration} = \emptyset$
- $\text{Fitting} \cap \text{Test} = \emptyset$
- $\text{Selection} \cap \text{Calibration} = \emptyset$
- $\text{Selection} \cap \text{Test} = \emptyset$
- $\text{Calibration} \cap \text{Test} = \emptyset$
- **Total Athletes**: $137 + 37 + 37 + 39 = 250$.
- **Total Observations**: $817 + 219 + 225 + 235 = 1,496$.

---

## 5. Audit Recommendations

1. **Retain Current State as Verified with Limitations**:
   Because Phase 5.1.2 champion model `v1.2.0` is already registered, trained, and tested, we do not silently retrain or alter test splits during this audit.
2. **Document Blended Independence Risk**:
   The validation cohort reuse introduces slight selection bias into the calibration scores (the champion model was selected partly because it performed well on `df_val`). However, because repeat trials ($k \ge 2$) use the parameter-free Persistence baseline rather than tree weights, this bias primarily impacts $k=1$ cold start.
3. **Future Pipeline Implementation**:
   When training model version `v2.0.0`, the training pipeline MUST adopt the formal 4-way split outlined in Section 4.
