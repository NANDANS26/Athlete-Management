# PHASE 5.1.2 — API & FRONTEND ALIGNMENT REPORT

## 1. Overview

This document reviews the schema synchronization between the FastAPI backend endpoints and the React + TypeScript frontend UI for Phase 5.1.2. The integration ensures full transparency regarding model strategy, calibrated interval bounds, finite-sample frequentist coverage notices, and prominent prototype disclaimers.

---

## 2. Backend API Alignment

### 2.1 `/api/v1/ai/predict` Endpoint
- **Handler**: `run_model_prediction` in `backend/app/api/v1/endpoints/ai.py`
- **Output Schema**:
  ```json
  {
    "status": "success",
    "athlete_id": "1bbecf27-743a-4df2-a4ce-38889fab4276",
    "metric_code": "SPRINT_40YD",
    "is_prediction_available": true,
    "predicted_value": 4.52,
    "unit": "s",
    "confidence_interval": [4.49, 4.55],
    "nominal_coverage": 0.90,
    "conformal_margin_s": 0.0300,
    "k1_margin_s": 0.1635,
    "ksub_margin_s": 0.0300,
    "trajectory_margin_s": 0.1635,
    "prediction_strategy": "historical_persistence_longitudinal",
    "trial_sequence": 2,
    "calibration_method": "split_conformal_stratified_persistence",
    "calibration_mode": "stratified",
    "model_version": "v1.2.0",
    "dataset_version": "ds-v1.0.0-20261125",
    "training_data_provenance": "open_athletics_combine_synthetic_benchmark",
    "experimental_designation": "EXPERIMENTAL_BENCHMARK_PROTOTYPE",
    "frequentist_coverage_notice": "Prediction interval [4.49s, 4.55s] derived via split conformal inference with nominal 90% frequentist coverage under exchangeability assumptions.",
    "disclaimer": "Correlative machine learning statistical projection. Not a clinical diagnosis, physiological test, or causal biological guarantee. Evaluated on synthetic combine benchmark series pending empirical study data.",
    "explanation": { ... }
  }
  ```

### 2.2 `/api/v1/ai/insights` and `/api/v1/ai/insights/{athlete_id}` Endpoints
- **Payload Enrichment**: Embedded `mlForecast` object updated to include `predictionStrategy`, `calibrationMethod`, `conformalMarginS`, `k1MarginS`, `ksubMarginS`, and `frequentistCoverageNotice`.

---

## 3. Frontend TypeScript Interface Alignment

### 3.1 `src/services/aiService.ts`
Updated the `MLForecastData` interface:
```typescript
export interface MLForecastData {
  athlete_id: string;
  metric_code: string;
  predicted_value: number;
  unit: string;
  confidence_interval: [number, number];
  nominal_coverage: number;
  conformal_margin_s?: number;
  k1_margin_s?: number;
  ksub_margin_s?: number;
  trajectory_margin_s?: number;
  prediction_strategy?: 'cold_start_demographic_tree' | 'historical_persistence_longitudinal';
  calibration_method?: string;
  frequentist_coverage_notice?: string;
  model_name: string;
  model_version: string;
  dataset_version: string;
  training_data_provenance: string;
  experimental_designation?: string;
  disclaimer: string;
  explanation: {
    feature_importances: Record<string, number>;
    top_drivers: Array<{
      feature: string;
      importance_pct: number;
      observed_value: number | string;
    }>;
    human_readable_summary: string;
  };
}
```

---

## 4. UI Rendering in `src/components/Athlete/AIInsights.tsx`

The `AIInsights.tsx` component was updated to render:
1. **Prominent Experimental Badge**:
   An Amber badge indicating `EXPERIMENTAL PROTOTYPE (BENCHMARK DATA)` in the card header.
2. **Strategy Indicator**:
   A blue badge indicating either `Demographic Tree Baseline (Cold Start)` or `Longitudinal Persistence Engine (k >= 2)`.
3. **Calibrated Interval Display**:
   Clear presentation of the predicted value alongside exact lower and upper bounds:
   `4.52s [4.49s – 4.55s] (90% Calibrated CI, +/- 0.0300s)`.
4. **Frequentist Notice**:
   Renders the formal notice explaining that the interval achieves 90% frequentist coverage across repeated samples under exchangeability.
5. **Research Disclaimer**:
   Prominently notes that the prototype was trained on synthetic combine benchmarks and is not validated for clinical or contract-binding scouting decisions.
