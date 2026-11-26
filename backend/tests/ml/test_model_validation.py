"""
Independent validation test suite for Phase 5.1 audit.
Verifies target leakage remediation, conformal prediction interval calibration,
non-causal explainability narratives, and inference metadata consistency.
"""

import numpy as np
import pandas as pd
import pytest
from starlette.testclient import TestClient
from sqlalchemy.orm import Session

from backend.ml.features.pipeline import FeaturePipeline
from backend.ml.inference.service import InferenceService
from backend.ml.evaluation.explainability import AthleticExplainabilityEngine
from backend.app.database.models.athlete import AthleteProfile
from backend.tests.ml.test_inference_service import register_user, auth_header


def test_first_trial_zero_target_leakage():
    """Verify that first-trial features do NOT copy the target value."""
    fp = FeaturePipeline(random_seed=42)
    sample_raw = pd.DataFrame([
        {
            "athlete_uuid": "ath_leak_check_01",
            "sport": "Football",
            "position": "Wide Receiver",
            "gender": "M",
            "age": 20.0,
            "height_cm": 180.0,
            "weight_kg": 85.0,
            "metric_code": "SPRINT_40YD",
            "trial_sequence": 1,
            "test_date": "2024-01-01 10:00:00",
            "days_since_first_trial": 0.0,
            "days_since_prior_trial": 0.0,
            "prior_metric_value": np.nan,  # Missing on trial 1
            "historical_mean_metric": np.nan,
            "historical_best_metric": np.nan,
            "days_rest": 3,
            "target_metric_value": 4.39,  # True target
            "source": "test"
        }
    ])
    
    # Fake training cohort baseline
    fp.training_cohort_means = {("Football", "Wide Receiver"): 4.52}
    fp.training_global_mean = 4.60

    df_trans = fp.transform_records(sample_raw)
    
    # Assert prior_metric_value is the cohort mean (4.52), NOT the target value (4.39)
    assert df_trans.loc[0, "prior_metric_value"] == 4.52
    assert df_trans.loc[0, "prior_metric_value"] != df_trans.loc[0, "target_metric_value"]
    assert df_trans.loc[0, "is_first_trial"] == 1


def test_conformal_prediction_interval_coverage():
    """Verify calibrated split-conformal interval achieves >= 85% empirical coverage on test set."""
    service = InferenceService("backend/ml/artifacts/champion_model_v1.joblib")
    service.load_model()
    
    assert service._package is not None
    calib = service._package.get("conformal_calibration", {})
    empirical_cov = calib.get("empirical_holdout_coverage_pct", 0.0)
    if isinstance(empirical_cov, dict):
        empirical_cov = empirical_cov.get("stratified_overall", 0.0)
    
    # Assert empirical coverage meets or exceeds 85% on unseen holdout test set
    assert empirical_cov >= 85.0, f"Empirical coverage {empirical_cov}% is below minimum acceptable threshold 85%"
    target_cov = calib.get("target_coverage_pct") or (calib.get("nominal_coverage", 0.0) * 100)
    assert target_cov == 90.0
    margin = calib.get("conformal_margin_s", 0)
    if isinstance(margin, dict):
        margin = margin.get("k1", 0)
    assert margin > 0.04


def test_explainability_non_causal_framing():
    """Verify that explainability narratives avoid ungrounded causal/biological claims."""
    explainer = AthleticExplainabilityEngine(
        feature_names=["prior_metric_value", "historical_best_metric"],
        feature_importances=np.array([0.85, 0.15]),
        conformal_margin=0.0732,
        coverage_level=0.90,
    )
    
    feat_vec = pd.Series({"prior_metric_value": 4.50, "historical_best_metric": 4.48, "is_first_trial": 0, "days_rest": 3})
    res = explainer.generate_explanation(4.49, feat_vec)
    
    summary = res["human_readable_summary"]
    notice = res["transparency_notice"]
    
    # Assert absence of unsupported causal claims
    assert "supercompensation" not in summary.lower()
    assert "neuromuscular force" not in summary.lower()
    assert "tissue synthesis" not in summary.lower()
    assert "guarantee" not in summary.lower()
    
    # Assert presence of statistical / non-causal disclaimer
    assert "correlative machine learning statistical projection" in notice.lower()
    assert "not a clinical diagnosis" in notice.lower()


def test_inference_api_returns_conformal_metadata(client: TestClient, db_session: Session):
    """Verify that /api/v1/ai/predict returns calibrated conformal metadata."""
    athlete = register_user(client, "athlete")
    profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == athlete["user_id"]).first()
    assert profile is not None
    ath_id = profile.id
    
    custom_feat = {
        "athlete_uuid": str(ath_id),
        "sport": "Football",
        "position": "Wide Receiver",
        "gender": "M",
        "age": 21.0,
        "height_cm": 182.0,
        "weight_kg": 85.0,
        "bmi": 25.6,
        "metric_code": "SPRINT_40YD",
        "trial_sequence": 2,
        "test_date": "2024-05-01 10:00:00",
        "days_since_first_trial": 60.0,
        "days_since_prior_trial": 60.0,
        "prior_metric_value": 4.52,
        "historical_mean_metric": 4.52,
        "historical_best_metric": 4.52,
        "days_rest": 3,
        "target_metric_value": 4.52,
        "source": "test"
    }

    res = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(athlete["access_token"]),
        json={"athlete_id": str(ath_id), "metric_code": "SPRINT_40YD", "custom_input": custom_feat},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "success"
    assert "nominal_coverage" in data
    assert data["nominal_coverage"] == 0.90
    assert "conformal_margin_s" in data
    assert data["conformal_margin_s"] > 0
    assert data["dataset_version"] in ("ds-v1.0.0-20261125", "ds-v2.0.0-phase5-consolidated")
