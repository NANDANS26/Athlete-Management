# PHASE 4: DATASET VERSIONING & STORAGE ARCHITECTURE

**Document ID:** `PHASE_4_DATASET_VERSIONING`  
**Current Active Version:** `ds-v1.0.0-20261125`  
**Status:** Approved for Production Model Training  

---

## 1. Versioning Protocol & Governance

The platform employs a deterministic, zero-overhead, file-based metadata versioning architecture avoiding heavyweight external SaaS dependencies (e.g., Feast, DVC) while providing complete reproducibility.

### Versioning Naming Scheme:
`ds-v<major>.<minor>.<patch>-<YYYYMMDD>`
- Current version: `ds-v1.0.0-20261125`

### Artifact Hierarchy:
```
backend/ml/data/
├── raw/
│   └── open_athletics_combine_longitudinal.csv
├── processed/
│   ├── validated_longitudinal_dataset.csv
│   └── provenance_manifest.json
└── dataset_metadata.json
```

---

## 2. Dataset Version Snapshot (`ds-v1.0.0-20261125`)

- **Dataset Identifier:** `DS-01-ATH-SPRINT-COMBINE`
- **Total Validated Records:** 1,496
- **Total Distinct Athletes:** 250
- **Raw File SHA-256 Checksum:** `168e7722e7a3da27ce51ec7a3f4e0b622b098accf8e93609661bfac0ca6ace9e`
- **Processed File SHA-256 Checksum:** `e30ca7ea3b715e2195fbc990146059d6e491c7a884fa646876c2d82937000ad2`
- **Sports Covered:** Football (American), Track & Field, Basketball, Soccer, Rugby.
- **Metric Code:** `SPRINT_40YD` (Standard unit: seconds).
- **Split Configuration:**
  - **Train:** 175 athletes (70%) — Grouped partition by `athlete_uuid`.
  - **Validation:** 37 athletes (15%) — Grouped partition by `athlete_uuid`.
  - **Holdout Test:** 38 athletes (15%) — Grouped partition by `athlete_uuid`.
- **Leakage Safeguards:** Absolute athlete disjointness verified. Backward-looking chronological aggregation ($t_{\text{obs}} < t_{\text{eval}}$).
- **Fixture Isolation:** Verified 100% disjoint from all 143 development fixture accounts.
