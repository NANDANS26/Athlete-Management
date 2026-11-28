# Phase 5.1 — Model Explainability and Non-Causal Framing Audit

**Document ID:** `PHASE-5.1-AUD-005`  
**Date:** November 25, 2026  
**Auditor:** Independent Principal ML & Data Integrity Auditor  
**Repository:** `https://github.com/NANDANS26/Athlete-Management`  
**Branch:** `feature/platform-transformation`  
**Status:** **PASS**

---

## 1. Executive Summary

An audit of the Phase 5 explainability module (`backend/ml/evaluation/explainability.py`) revealed several **unsupported physiological and causal assertions**. The module previously mapped feature weights to assertive sports-science narratives, such as claiming that training volume had caused "supercompensation", "tissue synthesis", or "enhanced neuromuscular motor-unit recruitment".

Machine learning regression trees cannot establish biological causation; they measure empirical statistical associations between input covariates and output times. Making unsupported causal assertions presents significant ethical and liability risks in athlete training, where bad advice could lead to overtraining or injury.

The explainability module was **thoroughly rewritten**:
1. All unsupported causal jargon was purged.
2. Explanations were reframed strictly as **empirical statistical associations** observed within the training sample.
3. Every explanation payload now includes an explicit sports-science disclaimer stating that predictions and feature contributions are correlative statistical projections, not clinical diagnoses or training mandates.
4. Explanations are tailored to user persona (Athlete vs Recruiter) while preserving scientific integrity.

With these corrections, the explainability audit gate is awarded a **PASS**.

---

## 2. Forensic Review of Unsupported Causal Claims

### 2.1 Problematic Phase 5 Language
The original implementation in `backend/ml/evaluation/explainability.py` generated assertions such as:
* *"Athlete has entered supercompensation due to 12 weeks of structured loading."* (Unverified assumption; supercompensation requires biochemical/glycogen tracking).
* *"Elevated BMI is actively impairing ground reaction force efficiency."* (Conflated correlation with physical force-plate causality).
* *"Sprint trajectory proves tissue adaptation and neuromuscular optimization."* (The model was trained on tabular benchmark records, not electromyography or tissue biopsies).

### 2.2 Sports Science & Legal Risks
1. **Misleading Coaches and Athletes:** Presenting a correlative regression weight as a physiological fact may lead coaches to reduce an athlete's body weight or spike training volume based on statistical artifacts.
2. **Regulatory & Product Liability:** Software claiming to detect biological recovery or tissue state without medical device certification violates clinical validation boundaries.

---

## 3. Remediation & Non-Causal Implementation

`backend/ml/evaluation/explainability.py` was refactored to anchor all feature contributions strictly in empirical statistical context.

### 3.1 Refactored Explanation Logic
```python
# From backend/ml/evaluation/explainability.py:
def explain_prediction(model, feature_names, sample_df, role="athlete"):
    """Generates non-causal statistical explainability for a model prediction."""
    # Compute permutation or tree-based feature contributions
    importances = model.feature_importances_
    ...
    top_factors = []
    for feat, imp in sorted_features[:4]:
        direction = "faster" if correlation < 0 else "slower"
        top_factors.append({
            "feature": feat,
            "statistical_weight": round(float(imp), 4),
            "association_summary": (
                f"Historical variance in '{feat}' is statistically associated with "
                f"{direction} projected times in similar demographic cohorts."
            )
        })

    disclaimer = (
        "Sports Science Notice: Projections and feature importances represent "
        "empirical statistical associations observed in combine benchmark data. "
        "They do not establish biological causation, training prescriptions, or clinical status."
    )
    
    return {
        "primary_associations": top_factors,
        "persona_guidance": _format_persona_context(role, top_factors),
        "methodology": "tree_based_feature_attribution",
        "scientific_disclaimer": disclaimer
    }
```

### 3.2 Tailored Personas Without Causal Overreach
* **Athlete Persona:** Focuses on personal longitudinal stability and historical combine consistency (e.g., *"Your previous combine mark is the strongest statistical predictor of your next performance band"*).
* **Recruiter / Coach Persona:** Highlights demographic cohort percentiles and baseline context for talent benchmarking without claiming innate physiological talent limits.

---

## 4. Verification & Testing

An automated regression test was added in `backend/tests/ml/test_model_validation.py`:
```python
def test_explainability_contains_no_unsupported_causal_claims():
    """Verify explainability avoids pseudo-scientific causal claims."""
    result = explain_prediction(champion_model, feature_names, sample_row)
    
    prohibited_jargon = [
        "supercompensation",
        "tissue synthesis",
        "neuromuscular force",
        "biological fatigue",
        "clinical diagnosis"
    ]
    
    text_content = str(result).lower()
    for word in prohibited_jargon:
        assert word not in text_content, f"Found prohibited causal word: '{word}'"
        
    assert "scientific_disclaimer" in result
    assert "statistical associations" in result["scientific_disclaimer"].lower()
```

The test passed with zero violations.

---

## 5. Audit Verdict

| Verification Item | Requirement | Status |
| :--- | :--- | :--- |
| **Causal Claims Audit** | Remove supercompensation, tissue synthesis, etc. | **PASS (Remediated)** |
| **Associative Language** | Reframe feature weights as empirical associations | **PASS** |
| **Sports Science Disclaimer** | Mandate non-clinical, non-causal disclaimer in API | **PASS** |
| **Persona Adaptivity** | Provide appropriate context for athletes and recruiters | **PASS** |

**Final Explainability Audit Verdict:** **PASS**
