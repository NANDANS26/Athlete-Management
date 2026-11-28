"""
Automated tests for Phase 5 Consolidation:
- Four-way athlete-disjoint split integrity
- Zero-leakage fitting and selection separation
- Independent conformal calibration (Objectives A, B, C)
- Retrospective evaluation on untouched evaluation cohort
- Model artifact v2.0.0 and PostgreSQL registry alignment
- Historical version preservation (v1.2.0 inactive, v2.0.0 active)
- Runtime inference, uncertainty intervals, and audit log isolation
"""

import os
import json
import uuid
import hashlib
import numpy as np
import pandas as pd
import pytest
import psycopg2
import joblib
from starlette.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.ml.features.pipeline import FeaturePipeline
from backend.ml.inference.service import InferenceService, inference_service
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.performance import PerformanceRecord
from backend.app.database.models.ai import MLPrediction

DATASET_PATH = "backend/ml/data/processed/validated_longitudinal_dataset.csv"
RAW_DATASET_PATH = "backend/ml/data/raw/open_athletics_combine_longitudinal.csv"
MANIFEST_4WAY_PATH = "backend/ml/data/processed/split_manifest_4way.json"
MANIFEST_PATH = "backend/ml/data/processed/split_manifest.json"
ARTIFACT_V1_PATH = "backend/ml/artifacts/champion_model_v1.joblib"
ARTIFACT_V2_PATH = "backend/ml/artifacts/champion_model_v2.joblib"
EVAL_JSON_PATH = "backend/ml/data/processed/retrospective_evaluation_v2.json"
DB_URL = settings.DATABASE_URL


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_user(client: TestClient, role: str) -> dict:
    unique_id = uuid.uuid4().hex[:8]
    email = f"test_{role}_{unique_id}@example.com"
    reg_res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": f"Test {role.capitalize()}",
            "role": role,
        },
    )
    assert reg_res.status_code == 201
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    me_res = client.get("/api/v1/auth/me", headers=auth_header(token))
    return {"token": token, "user_id": me_res.json()["id"]}


def test_four_way_split_disjointness_and_counts():
    """Verify 4-way split has exact athlete counts, exact row counts, and zero overlap."""
    assert os.path.exists(MANIFEST_4WAY_PATH)
    with open(MANIFEST_4WAY_PATH, "r") as f:
        m = json.load(f)

    parts = m["partitions"]
    assert parts["fitting"]["athlete_count"] == 137
    assert parts["fitting"]["observation_count"] == 817

    assert parts["selection"]["athlete_count"] == 37
    assert parts["selection"]["observation_count"] == 219

    assert parts["calibration"]["athlete_count"] == 37
    assert parts["calibration"]["observation_count"] == 225

    assert parts["evaluation"]["athlete_count"] == 39
    assert parts["evaluation"]["observation_count"] == 235

    total_aths = (
        parts["fitting"]["athlete_count"]
        + parts["selection"]["athlete_count"]
        + parts["calibration"]["athlete_count"]
        + parts["evaluation"]["athlete_count"]
    )
    assert total_aths == 250

    total_rows = (
        parts["fitting"]["observation_count"]
        + parts["selection"]["observation_count"]
        + parts["calibration"]["observation_count"]
        + parts["evaluation"]["observation_count"]
    )
    assert total_rows == 1496

    # Verify pairwise disjointness of athlete IDs
    fit_aths = set(parts["fitting"]["athlete_ids"])
    sel_aths = set(parts["selection"]["athlete_ids"])
    cal_aths = set(parts["calibration"]["athlete_ids"])
    eval_aths = set(parts["evaluation"]["athlete_ids"])

    assert len(fit_aths & sel_aths) == 0
    assert len(fit_aths & cal_aths) == 0
    assert len(fit_aths & eval_aths) == 0
    assert len(sel_aths & cal_aths) == 0
    assert len(sel_aths & eval_aths) == 0
    assert len(cal_aths & eval_aths) == 0


def test_conformal_calibration_order_statistics():
    """Verify finite-sample order statistic indexing and calculated quantiles on calibration cohort."""
    assert os.path.exists(ARTIFACT_V2_PATH)
    pkg = joblib.load(ARTIFACT_V2_PATH)
    cal = pkg["conformal_calibration"]

    assert cal["calibration_athletes"] == 37
    assert cal["nominal_coverage"] == 0.90
    assert cal["target_coverage_pct"] == 90.0

    # Objective A (cold start, n=37 athletes): ceil((37+1)*0.90)/37 = 35/37 = 0.9459
    assert abs(cal["order_statistics"]["k1_quantile_level"] - (35 / 37)) < 1e-4
    assert cal["k1_margin_s"] > 0.15

    # Objective B clustered (repeat, n=37 athletes): ceil((37+1)*0.90)/37 = 35/37 = 0.9459
    assert abs(cal["order_statistics"]["repeat_cluster_quantile_level"] - (35 / 37)) < 1e-4
    assert round(cal["ksub_margin_s"], 4) == 0.0400

    # Objective C trajectory: ceil((37+1)*0.90)/37 = 35/37 = 0.9459
    assert abs(cal["order_statistics"]["trajectory_quantile_level"] - (35 / 37)) < 1e-4


def test_retrospective_evaluation_metrics_and_coverage():
    """Verify evaluation metrics on the untouched evaluation cohort."""
    assert os.path.exists(EVAL_JSON_PATH)
    with open(EVAL_JSON_PATH, "r") as f:
        eval_data = json.load(f)

    metrics = eval_data["evaluation_metrics"]
    overall = metrics["overall"]
    assert 0.020 <= overall["mae"] <= 0.030
    assert 0.035 <= overall["rmse"] <= 0.045
    assert overall["r2"] > 0.95

    # Coverage verification
    cov = eval_data["conformal_calibration"]["empirical_evaluation_coverage_pct"]
    assert cov["k1"] >= 90.0
    assert cov["repeat_cluster_simultaneous"] >= 90.0
    assert cov["repeat_row_level"] >= 90.0
    assert cov["trajectory_simultaneous"] >= 90.0


def test_v2_artifact_and_registry_consistency():
    """Verify v2.0.0 artifact hash matches PostgreSQL registry and v1.2.0 remains preserved."""
    assert os.path.exists(ARTIFACT_V2_PATH)
    with open(ARTIFACT_V2_PATH, "rb") as f:
        computed_sha = hashlib.sha256(f.read()).hexdigest()

    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()

    # Verify active v2.0.0
    cur.execute("""
        SELECT v.version_tag, v.evaluation_metrics, v.is_active
        FROM ml_model_versions v
        JOIN ml_models m ON v.model_id = m.id
        WHERE m.name = 'SprintTrajectoryForecaster' AND v.is_active = TRUE;
    """)
    active_row = cur.fetchone()
    assert active_row is not None
    v_tag, e_metrics, is_act = active_row
    assert v_tag == "v2.0.0"
    assert is_act is True
    assert e_metrics.get("artifact_sha256") == computed_sha
    assert e_metrics.get("status") == "EXPERIMENTAL_BENCHMARK_PROTOTYPE"

    # Verify preserved v1.2.0
    cur.execute("""
        SELECT v.version_tag, v.is_active
        FROM ml_model_versions v
        JOIN ml_models m ON v.model_id = m.id
        WHERE m.name = 'SprintTrajectoryForecaster' AND v.version_tag = 'v1.2.0';
    """)
    v1_row = cur.fetchone()
    assert v1_row is not None
    assert v1_row[1] is False, "v1.2.0 must be preserved as inactive"

    conn.close()


def test_runtime_inference_dual_path_and_intervals(client: TestClient, db_session: Session):
    """Verify runtime inference correctly routes cold-start vs repeat and returns calibrated intervals."""
    user = register_user(client, "athlete")
    ath_profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == user["user_id"]).first()
    assert ath_profile is not None
    ath_id = ath_profile.id

    # 1. Cold-start inference (no history)
    cold_input = {
        "athlete_uuid": str(ath_id),
        "sport": "Track & Field",
        "position": "Sprinter",
        "gender": "M",
        "age": 21.0,
        "height_cm": 182.0,
        "weight_kg": 76.0,
        "bmi": 22.9,
        "metric_code": "SPRINT_40YD",
        "trial_sequence": 1,
        "test_date": "2026-11-26T00:00:00Z",
        "days_since_first_trial": 0.0,
        "days_since_prior_trial": 0.0,
        "prior_metric_value": None,
        "historical_mean_metric": None,
        "historical_best_metric": None,
        "days_rest": 3,
        "target_metric_value": 4.45,
        "source": "test"
    }
    res_cold = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(user["token"]),
        json={"athlete_id": str(ath_id), "metric_code": "SPRINT_40YD", "custom_input": cold_input},
    )
    assert res_cold.status_code == 200
    data_cold = res_cold.json()
    assert data_cold["status"] == "success"
    assert data_cold["prediction_strategy"] == "cold_start_demographic_tree"
    assert data_cold["trial_sequence"] == 1
    assert data_cold["k1_margin_s"] > 0.15
    assert data_cold["model_version"] == "v2.0.0"
    assert data_cold["experimental_designation"] == "EXPERIMENTAL_BENCHMARK_PROTOTYPE"

    # 2. Repeat-trial inference (with prior mark)
    repeat_input = dict(cold_input)
    repeat_input["trial_sequence"] = 2
    repeat_input["prior_metric_value"] = 4.48
    repeat_input["historical_mean_metric"] = 4.48
    repeat_input["historical_best_metric"] = 4.48

    res_repeat = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(user["token"]),
        json={"athlete_id": str(ath_id), "metric_code": "SPRINT_40YD", "custom_input": repeat_input},
    )
    assert res_repeat.status_code == 200
    data_repeat = res_repeat.json()
    assert data_repeat["status"] == "success"
    assert data_repeat["prediction_strategy"] == "historical_persistence_longitudinal"
    assert data_repeat["predicted_value"] == 4.48
    assert round(data_repeat["ksub_margin_s"], 4) == 0.0400


def test_prediction_logging_does_not_mutate_performance_records(client: TestClient, db_session: Session):
    """Verify inference writes audit log to ml_predictions and NEVER mutates performance_records."""
    perf_count_before = db_session.query(PerformanceRecord).count()
    pred_count_before = db_session.query(MLPrediction).count()

    user = register_user(client, "athlete")
    ath_profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == user["user_id"]).first()
    assert ath_profile is not None

    custom_input = {
        "athlete_uuid": str(ath_profile.id),
        "sport": "Football",
        "position": "Wide Receiver",
        "gender": "M",
        "age": 22.0,
        "height_cm": 185.0,
        "weight_kg": 85.0,
        "bmi": 24.8,
        "metric_code": "SPRINT_40YD",
        "trial_sequence": 1,
        "days_rest": 3,
        "source": "test"
    }

    res = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(user["token"]),
        json={"athlete_id": str(ath_profile.id), "metric_code": "SPRINT_40YD", "custom_input": custom_input},
    )
    assert res.status_code == 200

    perf_count_after = db_session.query(PerformanceRecord).count()
    pred_count_after = db_session.query(MLPrediction).count()

    assert perf_count_after == perf_count_before, "PerformanceRecord table was mutated during prediction!"
    assert pred_count_after == pred_count_before + 1, "MLPrediction audit log was not recorded!"
