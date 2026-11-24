# Phase 3.5 — AI Capabilities, ML Claims & Heuristic Classification Audit

**Audit Date:** November 24, 2026  
**Auditor:** Principal Software Engineer & AI Systems Auditor  

---

## 1. Context & Scope

Previous phase documentation discussed "AI Insights", "Injury Risk Screening", and "Performance Predictions". In accordance with Rule 4 (*Never invent ML results or model accuracy*), this audit evaluated every AI-related endpoint and database table to verify whether genuine machine learning models or algorithmic heuristics are in operation.

---

## 2. Classification of AI Subsystems

### Current Runtime State: Rule-Based Deterministic Heuristics
- **Endpoint:** `GET /api/v1/ai/insights`
- **Mechanism:** Evaluates athlete recovery records, active injury records, and self-reported sleep hours using clinical screening logic:
  - High Risk: Active physical limitations or recovery score < 50.
  - Moderate Risk: Elevated systemic fatigue (recovery < 70 or sleep < 6.5 hours).
  - Low Risk: Optimal readiness markers.
- **Classification:** `rule_based_heuristic` (NOT trained machine learning).

### Transparency Enforcement
To prevent misrepresenting heuristics as trained neural networks or predictive models, the `/api/v1/ai/insights` endpoint has been updated to explicitly return:
```json
{
  "injuryRisk": "Low",
  "riskColor": "emerald",
  "readinessScore": 85.0,
  "sleepDurationHours": 7.5,
  "hasTelemetry": true,
  "modelType": "rule_based_heuristic",
  "isTrainedModel": false,
  "disclaimer": "Heuristic assessment based on current recovery logs. Custom predictive ML models are scheduled for Phase 4."
}
```

---

## 3. Database ML Model Registry Readiness (Phase 4 Foundation)

The PostgreSQL database contains the foundational schema required for Phase 4 custom model training and deployment:
- `ml_models`: Model metadata (name, problem type, framework).
- `ml_model_versions`: Artifact paths, training hyperparameters, validation metrics (AUC, F1, RMSE).
- `ml_predictions`: Feature inputs, prediction outputs, probability scores, and explainability SHAP/feature importance logs.
- `ml_recommendations`: Actionable coaching guidance linked to specific predictions.

### Phase 4 Boundary Commitment
No mock model training, synthetic weights, or premature scikit-learn/PyTorch pipeline simulations have been introduced during Phase 3.5. Phase 4 will introduce real model training on validated datasets.
