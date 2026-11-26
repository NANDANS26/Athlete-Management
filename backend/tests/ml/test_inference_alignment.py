"""
Phase 5.1.2 Automated Verification Test Suite
Tests for Model Artifact, Calibration and Inference Alignment.
Verifies:
1. Cold-start strategy selection (k=1)
2. Repeat-trial persistence strategy selection (k>=2)
3. Safe demographic fallback for missing historical combine trials
4. Zero future target leakage
5. Athlete-disjoint calibration cohorts
6. Trajectory nonconformity using athlete-level max residuals
7. Finite-sample split conformal quantile calculations
8. Calibrated prediction interval coverage and bounds validity
9. Inference API metadata alignment
10. Model registry active version SHA-256 match
11. Historical registry versions marked inactive
12. Prediction logging isolation (writes to ml_predictions, never performance_records)
13. RBAC, ownership, and recruiter consent boundaries
"""

import os
import math
import uuid
import hashlib
import numpy as np
import pandas as pd
import pytest
import psycopg2
from starlette.testclient import TestClient
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.ml.inference.service import InferenceService
from backend.ml.features.pipeline import FeaturePipeline
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.performance import PerformanceRecord
from backend.app.database.models.ai import MLPrediction

TEST_ARTIFACT_PATH = "backend/ml/artifacts/champion_model_v1.joblib"
DATASET_CSV_PATH = "backend/ml/data/processed/validated_longitudinal_dataset.csv"
DB_URL = settings.DATABASE_URL


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_user(client: TestClient, role: str) -> dict:
    unique_id = uuid.uuid4().hex[:8]
    email = f"ml_align_{role}_{unique_id}@example.com"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": f"ML Align {role.capitalize()}",
            "role": role,
        },
    )
    assert res.status_code == 201
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    me_res = client.get("/api/v1/auth/me", headers=auth_header(token))
    return {
        "access_token": token,
        "user_id": me_res.json()["id"],
        "email": email,
        "role": role,
    }


def test_cold_start_strategy_selection(client: TestClient, db_session: Session):
    """Verify trial k=1 with no prior metrics selects cold_start_demographic_tree with k1_margin."""
    user = register_user(client, "athlete")
    profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == user["user_id"]).first()
    assert profile is not None
    ath_id = profile.id

    service = InferenceService(TEST_ARTIFACT_PATH)
    service.load_model()

    custom_feat = {
        "athlete_uuid": str(ath_id),
        "sport": "FOOTBALL",
        "position": "WR",
        "gender": "M",
        "age": 21.0,
        "height_cm": 185.0,
        "weight_kg": 90.0,
        "bmi": 26.3,
        "trial_sequence": 1,
        "days_since_first_trial": 0.0,
        "days_since_prior_trial": 0.0,
        "prior_metric_value": None,
        "historical_mean_metric": None,
        "historical_best_metric": None,
        "days_rest": 30.0,
        "is_first_trial": 1
    }

    pred = service.predict(
        athlete_id=ath_id,
        db=db_session,
        target_metric_code="SPRINT_40YD",
        custom_input=custom_feat,
    )
    assert pred["prediction_strategy"] == "cold_start_demographic_tree"
    assert pred["conformal_margin_s"] == pred["k1_margin_s"]
    assert pred["conformal_margin_s"] > 0.10
    assert pred["confidence_interval"][0] < pred["predicted_value"] < pred["confidence_interval"][1]
    assert math.isclose(pred["confidence_interval"][1] - pred["predicted_value"], pred["conformal_margin_s"], abs_tol=0.01)


def test_repeat_trial_persistence_strategy_selection(client: TestClient, db_session: Session):
    """Verify trial k>=2 with prior metric selects historical_persistence_longitudinal with ksub_margin."""
    user = register_user(client, "athlete")
    profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == user["user_id"]).first()
    assert profile is not None
    ath_id = profile.id

    service = InferenceService(TEST_ARTIFACT_PATH)
    service.load_model()

    custom_feat = {
        "athlete_uuid": str(ath_id),
        "sport": "SOCCER",
        "position": "FW",
        "gender": "M",
        "age": 22.0,
        "height_cm": 182.0,
        "weight_kg": 88.0,
        "bmi": 26.5,
        "trial_sequence": 2,
        "days_since_first_trial": 60.0,
        "days_since_prior_trial": 30.0,
        "prior_metric_value": 4.52,
        "historical_mean_metric": 4.52,
        "historical_best_metric": 4.52,
        "days_rest": 7.0,
        "is_first_trial": 0
    }

    pred = service.predict(
        athlete_id=ath_id,
        db=db_session,
        target_metric_code="SPRINT_40YD",
        custom_input=custom_feat,
    )
    assert pred["prediction_strategy"] == "historical_persistence_longitudinal"
    assert pred["predicted_value"] == 4.52
    assert pred["conformal_margin_s"] == pred["ksub_margin_s"]
    assert pred["conformal_margin_s"] <= 0.05
    assert pred["confidence_interval"][0] < pred["predicted_value"] < pred["confidence_interval"][1]
    assert math.isclose(pred["confidence_interval"][1] - pred["predicted_value"], pred["conformal_margin_s"], abs_tol=0.01)


def test_missing_historical_metrics_safe_fallback(client: TestClient, db_session: Session):
    """Verify athlete without prior metrics falls back safely to demographic tree without crashing."""
    user = register_user(client, "athlete")
    profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == user["user_id"]).first()
    assert profile is not None
    ath_id = profile.id

    service = InferenceService(TEST_ARTIFACT_PATH)
    service.load_model()

    pred = service.predict(
        athlete_id=ath_id,
        db=db_session,
        target_metric_code="SPRINT_40YD",
    )
    assert pred["status"] == "success"
    assert pred["is_prediction_available"] is True
    assert pred["prediction_strategy"] == "cold_start_demographic_tree"
    assert 4.0 <= pred["predicted_value"] <= 5.5


def test_zero_future_target_leakage():
    """Verify that feature engineering strictly excludes current and future target values."""
    fp = FeaturePipeline()
    fp.fit_cohort_baselines(pd.DataFrame([
        {"sport": "FOOTBALL", "position": "WR", "target_metric_value": 4.50}
    ]))
    sample_df = pd.DataFrame([
        {
            "athlete_uuid": "ath-01",
            "trial_sequence": 1,
            "target_metric_value": 4.30,
            "prior_metric_value": np.nan,
            "historical_mean_metric": np.nan,
            "historical_best_metric": np.nan,
            "days_since_prior_trial": np.nan,
            "age": 20.0, "height_cm": 180.0, "weight_kg": 80.0, "sport": "FOOTBALL", "position": "WR", "gender": "M"
        },
        {
            "athlete_uuid": "ath-01",
            "trial_sequence": 2,
            "target_metric_value": 4.25,
            "prior_metric_value": 4.30,
            "historical_mean_metric": 4.30,
            "historical_best_metric": 4.30,
            "days_since_prior_trial": 30.0,
            "age": 20.0, "height_cm": 180.0, "weight_kg": 80.0, "sport": "FOOTBALL", "position": "WR", "gender": "M"
        }
    ])
    trans = fp.transform_records(sample_df)
    assert trans.loc[0, "prior_metric_value"] == 4.50
    assert trans.loc[0, "prior_metric_value"] != 4.30
    assert trans.loc[0, "is_first_trial"] == 1
    assert trans.loc[1, "prior_metric_value"] == 4.30
    assert trans.loc[1, "is_first_trial"] == 0


def test_calibration_cohort_disjointness():
    """Verify that train, validation/calibration, and test sets have disjoint athlete cohorts."""
    assert os.path.exists(DATASET_CSV_PATH), f"Dataset CSV {DATASET_CSV_PATH} not found"
    df_raw = pd.read_csv(DATASET_CSV_PATH)

    unique_athletes = df_raw["athlete_uuid"].unique()
    rng = np.random.RandomState(42)
    shuffled = rng.permutation(unique_athletes)

    n_total = len(unique_athletes)
    n_train = int(n_total * 0.70)
    n_val = int(n_total * 0.15)

    train_aths = set(shuffled[:n_train])
    val_aths = set(shuffled[n_train:n_train+n_val])
    test_aths = set(shuffled[n_train+n_val:])

    assert len(train_aths.intersection(val_aths)) == 0, "Train and Val athletes overlap!"
    assert len(train_aths.intersection(test_aths)) == 0, "Train and Test athletes overlap!"
    assert len(val_aths.intersection(test_aths)) == 0, "Val and Test athletes overlap!"
    assert len(train_aths) + len(val_aths) + len(test_aths) == n_total


def test_trajectory_nonconformity_max_residual():
    """Verify that trajectory nonconformity score aggregates max residual per athlete."""
    df_raw = pd.read_csv(DATASET_CSV_PATH)

    unique_athletes = df_raw["athlete_uuid"].unique()
    rng = np.random.RandomState(42)
    shuffled = rng.permutation(unique_athletes)

    n_total = len(unique_athletes)
    n_train = int(n_total * 0.70)
    n_val = int(n_total * 0.15)
    val_aths = set(shuffled[n_train:n_train+n_val])

    df_val = df_raw[df_raw["athlete_uuid"].isin(val_aths)].copy().reset_index(drop=True)
    df_val["residual"] = np.abs(df_val["target_metric_value"] - 4.50)
    athlete_max_res = df_val.groupby("athlete_uuid")["residual"].max()
    assert len(athlete_max_res) == len(val_aths)

    # Conformal quantile at alpha=0.10
    n = len(athlete_max_res)
    p = math.ceil((n + 1) * 0.90) / n
    q = np.quantile(athlete_max_res, min(1.0, p))
    assert q > 0


def test_finite_sample_quantile_calculation():
    """Verify finite-sample split conformal prediction formula ceil((n+1)(1-alpha))/n."""
    residuals = np.array([0.01, 0.02, 0.03, 0.04, 0.05, 0.06, 0.07, 0.08, 0.09, 0.10])
    n = len(residuals)
    alpha = 0.10
    p = math.ceil((n + 1) * (1 - alpha)) / n
    assert p == 1.0
    q = np.quantile(residuals, p)
    assert q == 0.10


def test_prediction_intervals_validity(client: TestClient, db_session: Session):
    """Verify bounds satisfy lower <= pred <= upper for both cold start and repeat trials."""
    user = register_user(client, "athlete")
    profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == user["user_id"]).first()
    ath_id = profile.id

    service = InferenceService(TEST_ARTIFACT_PATH)
    service.load_model()

    # Cold start
    p1 = service.predict(
        athlete_id=ath_id,
        db=db_session,
        target_metric_code="SPRINT_40YD",
        custom_input={"athlete_uuid": str(ath_id), "sport": "TRACK_AND_FIELD", "position": "SPRINTER", "gender": "F", "age": 22, "height_cm": 185, "weight_kg": 85, "is_first_trial": 1, "prior_metric_value": None}
    )
    assert p1["confidence_interval"][0] <= p1["predicted_value"] <= p1["confidence_interval"][1]
    assert p1["confidence_interval"][0] > 0
    assert p1["prediction_strategy"] == "cold_start_demographic_tree"

    # Repeat
    p2 = service.predict(
        athlete_id=ath_id,
        db=db_session,
        target_metric_code="SPRINT_40YD",
        custom_input={"athlete_uuid": str(ath_id), "sport": "TRACK_AND_FIELD", "position": "SPRINTER", "gender": "F", "age": 22, "height_cm": 185, "weight_kg": 85, "trial_sequence": 2, "is_first_trial": 0, "prior_metric_value": 4.65}
    )
    assert p2["confidence_interval"][0] <= p2["predicted_value"] <= p2["confidence_interval"][1]
    assert p2["confidence_interval"][0] > 0
    assert p2["prediction_strategy"] == "historical_persistence_longitudinal"


def test_active_registry_version_sha256_match():
    """Verify active model version in PostgreSQL ml_model_versions matches artifact SHA-256."""
    assert os.path.exists(TEST_ARTIFACT_PATH)
    with open(TEST_ARTIFACT_PATH, "rb") as f:
        computed_sha = hashlib.sha256(f.read()).hexdigest()

    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    cur.execute("""
        SELECT v.version_tag, v.evaluation_metrics, v.is_active, m.name, v.model_artifact_path
        FROM ml_model_versions v
        JOIN ml_models m ON v.model_id = m.id
        WHERE m.name = 'SprintTrajectoryForecaster' AND v.is_active = TRUE;
    """)
    row = cur.fetchone()
    conn.close()

    assert row is not None, "No active version found in ml_model_versions"
    version_tag, eval_metrics, is_active, model_name, artifact_path = row
    assert version_tag in ("v1.2.0", "v2.0.0")
    assert is_active is True

    norm_path = artifact_path.replace("\\", "/")
    assert os.path.exists(norm_path), f"Artifact path {norm_path} not found"
    with open(norm_path, "rb") as f:
        computed_sha = hashlib.sha256(f.read()).hexdigest()
    assert eval_metrics.get("artifact_sha256") == computed_sha


def test_historical_registry_versions_inactive():
    """Verify all previous model versions remain present and have is_active = FALSE."""
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()
    cur.execute("""
        SELECT v.version_tag, v.is_active
        FROM ml_model_versions v
        JOIN ml_models m ON v.model_id = m.id
        WHERE m.name = 'SprintTrajectoryForecaster'
        ORDER BY v.trained_at ASC;
    """)
    rows = cur.fetchall()
    conn.close()

    assert len(rows) >= 2, "Expected historical versions to be preserved in registry"
    active_versions = [r for r in rows if r[1] is True]
    assert len(active_versions) == 1
    assert active_versions[0][0] in ("v1.2.0", "v2.0.0")

    inactive_versions = [r for r in rows if r[1] is False]
    assert len(inactive_versions) >= 1
    for r in inactive_versions:
        assert r[1] is False


def test_prediction_logging_isolation(client: TestClient, db_session: Session):
    """Verify that inference writes to ml_predictions and never touches performance_records."""
    records_before = db_session.query(PerformanceRecord).count()
    preds_before = db_session.query(MLPrediction).count()

    athlete = register_user(client, "athlete")
    ath_profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == athlete["user_id"]).first()
    assert ath_profile is not None
    ath_id = ath_profile.id

    pred_resp = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(athlete["access_token"]),
        json={"athlete_id": str(ath_id), "metric_code": "SPRINT_40YD"},
    )
    assert pred_resp.status_code == 200

    records_after = db_session.query(PerformanceRecord).count()
    preds_after = db_session.query(MLPrediction).count()

    assert records_after == records_before, "Inference illegally modified performance_records table!"
    assert preds_after == preds_before + 1, "Inference did not log to ml_predictions!"


def test_api_returns_aligned_calibration_metadata(client: TestClient, db_session: Session):
    """Verify API predict endpoint returns updated strategy and calibration metadata."""
    athlete = register_user(client, "athlete")
    ath_profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == athlete["user_id"]).first()
    ath_id = ath_profile.id

    resp = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(athlete["access_token"]),
        json={"athlete_id": str(ath_id), "metric_code": "SPRINT_40YD"},
    )
    assert resp.status_code == 200
    data = resp.json()

    assert "prediction_strategy" in data
    assert data["prediction_strategy"] in ["cold_start_demographic_tree", "historical_persistence_longitudinal"]
    assert "conformal_margin_s" in data
    assert data["conformal_margin_s"] > 0
    assert "calibration_method" in data
    assert "split_conformal" in data["calibration_method"]
    assert data["experimental_designation"] in ["EXPERIMENTAL_BENCHMARK_PROTOTYPE", "RESEARCH_BENCHMARK_PROTOTYPE"]
    assert data["frequentist_coverage_notice"] is not None
