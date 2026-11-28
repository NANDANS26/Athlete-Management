"""
Tests for ML Inference Service, Model Artifact Packaging, and AI Endpoints.
Verifies Stage 5.6 and Stage 5.8 requirements.
"""

import os
import uuid
import pytest
from starlette.testclient import TestClient
from sqlalchemy.orm import Session

from backend.ml.inference.service import InferenceService
from backend.app.database.models.athlete import AthleteProfile


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def register_user(client: TestClient, role: str) -> dict:
    unique_id = uuid.uuid4().hex[:8]
    email = f"ml_{role}_{unique_id}@example.com"
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": f"ML Test {role.capitalize()}",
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


def test_inference_service_artifact_loading():
    """Verify inference service loads champion model artifact correctly."""
    service = InferenceService("backend/ml/artifacts/champion_model_v1.joblib")
    service.load_model()
    assert service._model is not None
    assert service._explainer is not None
    assert service._feature_pipeline is not None
    assert service._version_tag in ("v1.0.0", "v1.2.0")


def test_inference_prediction_with_custom_features(client: TestClient, db_session: Session):
    """Verify inference prediction with valid feature vector returns CI and explanation."""
    user = register_user(client, "athlete")
    profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == user["user_id"]).first()
    assert profile is not None
    ath_id = profile.id

    service = InferenceService()
    custom_feat = {
        "athlete_uuid": str(ath_id),
        "sport": "Football",
        "position": "Wide Receiver",
        "gender": "M",
        "age": 21.5,
        "height_cm": 185.0,
        "weight_kg": 88.0,
        "bmi": 25.7,
        "metric_code": "SPRINT_40YD",
        "trial_sequence": 3,
        "test_date": "2024-06-01 10:00:00",
        "days_since_first_trial": 120.0,
        "days_since_prior_trial": 45.0,
        "prior_metric_value": 4.48,
        "historical_mean_metric": 4.50,
        "historical_best_metric": 4.48,
        "days_rest": 3,
        "target_metric_value": 4.48,
        "source": "test"
    }

    res = service.predict(
        athlete_id=ath_id,
        db=db_session,
        target_metric_code="SPRINT_40YD",
        custom_input=custom_feat,
    )
    assert res["status"] == "success"
    assert res["is_prediction_available"] is True
    assert 4.0 <= res["predicted_value"] <= 5.5
    assert len(res["confidence_interval"]) == 2
    assert res["confidence_interval"][0] < res["confidence_interval"][1]
    assert "top_drivers" in res["explanation"]
    assert "human_readable_summary" in res["explanation"]


def test_api_models_endpoint(client: TestClient, db_session: Session):
    """Verify GET /api/v1/ai/models returns registered models and active versions."""
    user = register_user(client, "athlete")
    res = client.get("/api/v1/ai/models", headers=auth_header(user["access_token"]))
    assert res.status_code == 200
    data = res.json()
    assert "models" in data
    assert len(data["models"]) >= 1
    model = data["models"][0]
    assert model["name"] == "SprintTrajectoryForecaster"
    assert model["task_type"] == "regression"
    assert model["active_version"] is not None
    assert model["active_version"]["version_tag"] in ("v1.0.0", "v1.2.0", "v2.0.0")


def test_api_predict_consent_and_authorization(client: TestClient, db_session: Session):
    """Verify recruiter without consent is rejected with 403 Forbidden on /api/v1/ai/predict."""
    athlete = register_user(client, "athlete")
    recruiter = register_user(client, "recruiter")

    ath_profile = db_session.query(AthleteProfile).filter(AthleteProfile.user_id == athlete["user_id"]).first()
    assert ath_profile is not None
    ath_id = ath_profile.id

    # Recruiter attempting to predict without consent -> 403 Forbidden
    res = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(recruiter["access_token"]),
        json={"athlete_id": str(ath_id), "metric_code": "SPRINT_40YD"},
    )
    assert res.status_code == 403
    err_body = res.json()
    err_msg = err_body.get("error", {}).get("message", "") or err_body.get("detail", "")
    assert "Consent required" in err_msg or "Unauthorized" in err_msg

    # Athlete predicting for self -> 200 OK (returns honest status or prediction)
    res_ath = client.post(
        "/api/v1/ai/predict",
        headers=auth_header(athlete["access_token"]),
        json={"athlete_id": str(ath_id), "metric_code": "SPRINT_40YD"},
    )
    assert res_ath.status_code == 200
    data = res_ath.json()
    assert data["status"] in ("success", "insufficient_data")
