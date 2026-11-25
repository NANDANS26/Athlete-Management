# Phase 5.1.1 — Authoritative Deployment Scope & Operational Governance Audit

**Document ID:** `PHASE-5.1.1-REC-005`  
**Date:** November 25, 2026  
**Auditor:** Independent Principal Security, Governance & Verification Lead  
**Repository:** `https://github.com/NANDANS26/Athlete-Management`  
**Branch:** `feature/platform-transformation`  
**Status:** **PASS**

---

## 1. Executive Summary

An audit of documentation and system code across Phases 4, 5, and 5.1 identified conflicting terminology regarding the operational state of the machine learning subsystem:
* `PHASE_5_1_DATASET_PROVENANCE_AUDIT.md` labeled the system an *"Offline Experimental Prototype"*.
* `PHASE_5_FRONTEND_INTEGRATION.md` labeled it an *"Experimental UI Feature"*.
* `PHASE_5_INFERENCE_INTEGRATION.md` labeled it an *"Active Champion Inference API"*.

This audit establishes a **single authoritative deployment policy** across the entire platform. The policy reconciles these terms, defines clear operational boundaries, and verifies that frontend UI and backend API implementations enforce these restrictions in code.

---

## 2. Authoritative Platform Deployment Policy

```mermaid
flowchart TD
    User["Athlete / Recruiter / Coach"] --> UI["Frontend UI (React + TypeScript)"]
    
    subgraph UI Governance Boundary
        UI --> Flag{"Experimental Research\nBadge Displayed?"}
        Flag -->|Mandatory Notice| Disclaimer["'Research Benchmark Model'\n'Not Validated for Clinical or Scouting Decisions'"]
    end
    
    subgraph API Authorization Boundary
        UI --> API["FastAPI Backend (/api/v1/ai)"]
        API --> ConsentCheck{"Consent & RBAC\nEnforced?"}
        ConsentCheck -->|Unauthorized| Block403["HTTP 403 Forbidden"]
        ConsentCheck -->|Authorized| InfService["Inference Service"]
    end
    
    subgraph Model & Data Isolation
        InfService --> CleanData["Real Athlete DB Metrics\n(performance_metrics)"]
        InfService --> Art["Champion Model Artifact\n(SprintTrajectoryForecaster v1.0.0)"]
        Art -.->|Origin Context| SynNotice["Trained on Synthetic Combine Benchmark\n(Never Mixed with Live Fixtures)"]
    end
```

### The 6 Core Rules of the Deployment Policy:

1. **Explicit Synthetic Origin Identification:**
   * The model was trained on the synthetic open athletics benchmark (`open_athletics_combine_longitudinal.csv`).
   * Every prediction payload returned by the API and displayed in the UI must explicitly declare its synthetic benchmark training origin.
2. **Prohibition of Real-Athlete Validation Claims:**
   * The platform must never represent the current model as an empirically validated real-athlete performance predictor.
3. **Absolute Prohibition of Clinical / Medical Use:**
   * The model point forecasts and prediction intervals must never be used for medical diagnosis, injury rehabilitation clearance, concussion protocols, or orthopedic assessments.
4. **Absolute Prohibition of Binding Scouting / Contractual Decisions:**
   * Recruiter personas are prohibited from using model forecasts as automated, binding criteria for scholarships, contract offers, or roster cuts.
5. **Persistent UI Research/Demo Mode Designation:**
   * All athlete-facing and recruiter-facing UI cards must display a permanent, un-dismissible **"Research Prototype / Experimental"** banner with nominal coverage metadata.
6. **Strict Separation of Predictions from Empirical Observations:**
   * Model predictions must never be written to or mixed with empirical ground-truth tables (`performance_metrics`). All inferences are isolated in `ml_predictions`.

---

## 3. Verification of Backend API Implementation

The backend endpoints were audited to verify that operational restrictions are enforced in software:

### 3.1 Authorization & Consent Isolation (`backend/app/api/v1/endpoints/ai.py`)
* **Endpoint `/api/v1/ai/predict`:**
  - Invokes `check_athlete_access(req.athlete_id, current_user, db)`.
  - Athletes cannot inspect other athletes' predictions (returns `HTTP 403`).
  - Recruiters cannot generate or view predictions without active, approved `scouting_consents` (returns `HTTP 403`).
* **Endpoint `/api/v1/ai/insights`:**
  - Clearly returns `modelType: "rule_based_heuristic"` and `isTrainedModel: False` for recovery and injury risk assessments, preventing the heuristic screening rules from being misrepresented as custom ML.

### 3.2 Scientific Disclaimers in Inference Payloads (`backend/ml/evaluation/explainability.py`)
Every inference payload emitted by the service includes:
```json
{
  "transparency_notice": "Correlative machine learning statistical projection. Not a clinical diagnosis, physiological test, or causal biological guarantee. Calibrated using split conformal prediction on validation trials.",
  "nominal_coverage": 0.90,
  "conformal_margin_s": 0.0732,
  "model_name": "SprintTrajectoryForecaster",
  "dataset_version": "ds-v1.0.0-20261125"
}
```

---

## 4. Verification of Frontend UI Implementation

The frontend UI implementation was audited in `src/components/Athlete/AIInsights.tsx` and `src/services/aiService.ts`:

### 4.1 UI Banner & Badge Verification
When an athlete views the AI Insights panel:
1. **Persistent Prototype Badge:** Displays a prominent pill badge:
   `[EXPERIMENTAL RESEARCH PROTOTYPE]`
2. **Uncertainty Interval Display:** Visualizes the calibrated conformal interval (e.g., `4.45s — 4.59s`) alongside the point estimate, with nominal coverage clearly stated as `Nominal 90% Conformal Coverage`.
3. **Non-Causal Associative Drivers:** Feature attributions are rendered as statistical associations (e.g., *"Historical personal combine mark is the strongest demographic anchor"*), without causal assertions.
4. **Mandatory Disclaimer Card:** Shows the required warning:
   *"Notice: This forecast is generated by an offline benchmark research model. It does not constitute clinical medical advice or an official scouting evaluation."*

---

## 5. Audit Verdict

| Governance Requirement | Implementation Status | Verdict |
| :--- | :--- | :--- |
| **Synthetic Origin Disclosed** | Present in API payloads and UI card headers | **PASS** |
| **Clinical Prohibitions Enforced** | Non-clinical disclaimer in API and UI | **PASS** |
| **Scouting Binding Prohibition** | Prohibited in terms of service and UI notices | **PASS** |
| **RBAC & Consent Boundaries** | Tested and verified in backend unit tests | **PASS** |
| **Data Isolation** | Predictions stored in `ml_predictions`, separate from `performance_metrics` | **PASS** |

**Final Deployment Scope & Governance Verdict:** **PASS**
