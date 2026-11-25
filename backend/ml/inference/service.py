"""
Backend Inference Service for Machine Learning Models.
Manages model loading, athlete feature extraction, prediction execution,
explainability generation, and audit logging into PostgreSQL.
"""

import os
import uuid
import joblib
from datetime import datetime, timezone
from typing import Dict, Any, Optional, Tuple, List
import pandas as pd
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.database.models.ai import MLModel, MLModelVersion, MLPrediction
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.performance import PerformanceRecord, PerformanceTest
from backend.ml.data.normalization import calculate_bmi


class InferenceService:
    def __init__(self, artifact_path: Optional[str] = None):
        self.artifact_path = artifact_path or "backend/ml/artifacts/champion_model_v1.joblib"
        self._package: Optional[Dict[str, Any]] = None
        self._model = None
        self._feature_pipeline = None
        self._explainer = None
        self._version_id: Optional[uuid.UUID] = None
        self._version_tag = "v1.0.0"

    def load_model(self, db: Optional[Session] = None):
        """Load model artifact from disk and sync version ID with database."""
        if self._package is None:
            if not os.path.exists(self.artifact_path):
                raise FileNotFoundError(f"Champion model artifact not found at: {self.artifact_path}")
            self._package = joblib.load(self.artifact_path)
            self._model = self._package["model"]
            self._feature_pipeline = self._package["feature_pipeline"]
            self._explainer = self._package["explainer"]
            self._version_tag = self._package.get("version_tag", "v1.0.0")

        if db:
            active_ver = db.scalars(
                select(MLModelVersion).where(MLModelVersion.is_active == True).order_by(desc(MLModelVersion.trained_at))
            ).first()
            if not active_ver:
                # Seed registered champion model into current database
                model_entry = db.scalars(select(MLModel).where(MLModel.name == "SprintTrajectoryForecaster")).first()
                if not model_entry:
                    model_entry = MLModel(
                        name="SprintTrajectoryForecaster",
                        task_type="regression",
                        description="Supervised gradient boosted regression model forecasting future sprint metrics with confidence intervals."
                    )
                    db.add(model_entry)
                    db.flush()

                active_ver = MLModelVersion(
                    id=uuid.uuid4(),
                    model_id=model_entry.id,
                    version_tag=self._version_tag,
                    is_active=True,
                    model_artifact_path=self.artifact_path,
                    evaluation_metrics=self._package.get("evaluation_metrics") if self._package else None,
                    trained_at=datetime.now(timezone.utc),
                )
                db.add(active_ver)
                db.commit()

            self._version_id = active_ver.id
            self._version_tag = active_ver.version_tag

    def extract_features_for_athlete(
        self, athlete_id: uuid.UUID, db: Session, target_metric_code: str = "SPRINT_40YD"
    ) -> Tuple[Optional[pd.DataFrame], bool, str]:
        """
        Extract feature vector for an athlete from their database profile and performance history.
        Returns: (feature_df, has_sufficient_data, status_message)
        """
        profile = db.get(AthleteProfile, athlete_id)
        if not profile:
            return None, False, f"Athlete profile not found for ID: {athlete_id}"

        # Fetch performance test for target metric
        test_records = db.scalars(
            select(PerformanceRecord)
            .where(
                PerformanceRecord.athlete_id == athlete_id,
            )
            .order_by(PerformanceRecord.test_date)
        ).all()

        # Check if athlete has performance history
        relevant_records = [
            r for r in test_records
            if "sprint" in (r.test_name or "").lower() or "40" in (r.test_name or "").lower()
        ]

        # Anthropometrics & Profile defaults
        height_cm = profile.height_cm or 180.0
        weight_kg = profile.weight_kg or 80.0
        bmi = calculate_bmi(height_cm, weight_kg)
        age = 22.0  # default athletic cohort age if DOB not set
        if profile.date_of_birth:
            diff_days = (datetime.now().date() - profile.date_of_birth).days
            age = round(diff_days / 365.25, 1)

        sport = profile.sport or "Football"
        position = profile.position or "Wide Receiver"
        gender = profile.gender or "M"

        # Check for sufficient longitudinal data
        if len(relevant_records) < 2:
            return None, False, (
                f"Insufficient longitudinal observations: Athlete has {len(relevant_records)} recorded trials "
                f"for {target_metric_code}. At least 2 verified trials are required for personalized trajectory forecasting."
            )

        # Build longitudinal stats from existing records
        vals = [r.metric_value for r in relevant_records]
        prior_val = vals[-1]
        hist_mean = round(sum(vals) / len(vals), 3)
        hist_best = min(vals)  # lower is better for sprint
        trial_seq = len(vals) + 1
        delta_prior = round(vals[-1] - vals[-2], 3) if len(vals) >= 2 else 0.0

        days_since_first = 180.0
        days_since_prior = 45.0
        if len(relevant_records) >= 2:
            days_since_first = (relevant_records[-1].test_date - relevant_records[0].test_date).total_seconds() / 86400.0
            days_since_prior = (relevant_records[-1].test_date - relevant_records[-2].test_date).total_seconds() / 86400.0

        raw_dict = {
            "athlete_uuid": str(athlete_id),
            "sport": sport,
            "position": position,
            "gender": gender,
            "age": age,
            "height_cm": height_cm,
            "weight_kg": weight_kg,
            "bmi": bmi,
            "metric_code": target_metric_code,
            "trial_sequence": trial_seq,
            "test_date": datetime.now(timezone.utc),
            "days_since_first_trial": round(days_since_first, 1),
            "days_since_prior_trial": round(days_since_prior, 1),
            "prior_metric_value": prior_val,
            "historical_mean_metric": hist_mean,
            "historical_best_metric": hist_best,
            "days_rest": 3,
            "target_metric_value": prior_val,  # placeholder
            "source": "db_inference"
        }

        df_single = pd.DataFrame([raw_dict])
        return df_single, True, "Sufficient longitudinal observations available."

    def predict(
        self,
        athlete_id: uuid.UUID,
        db: Session,
        target_metric_code: str = "SPRINT_40YD",
        custom_input: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Execute model inference with explainability and record prediction in database."""
        self.load_model(db)

        # 1. Extract features or use custom feature override
        if custom_input:
            df_input = pd.DataFrame([custom_input])
            has_data = True
            msg = "Custom feature payload supplied."
        else:
            df_input, has_data, msg = self.extract_features_for_athlete(athlete_id, db, target_metric_code)

        if not has_data:
            return {
                "status": "insufficient_data",
                "athlete_id": str(athlete_id),
                "metric_code": target_metric_code,
                "is_prediction_available": False,
                "predicted_value": None,
                "unit": "s",
                "confidence_interval": None,
                "message": msg,
                "model_version": self._version_tag,
                "model_name": "SprintTrajectoryForecaster",
                "required_action": "Log at least 2 verified performance trials for this metric to unlock ML forecasting."
            }

        # 2. Prepare X matrix
        df_feat = self._feature_pipeline.transform_records(df_input)
        X, _ = self._feature_pipeline.prepare_xy(df_feat, is_training=False)

        # 3. Model Inference
        raw_pred = float(self._model.predict(X)[0])
        pred_val = round(raw_pred, 2)

        # 4. Explainability & Confidence Interval
        row_series = X.iloc[0]
        explanation = self._explainer.generate_explanation(
            predicted_value=pred_val,
            feature_vector=row_series,
            metric_code=target_metric_code
        )

        ci = explanation["confidence_interval_90"]
        nominal_coverage = explanation.get("nominal_coverage", 0.90)

        # 5. Persist prediction in PostgreSQL
        prediction_record = MLPrediction(
            id=uuid.uuid4(),
            model_version_id=self._version_id,
            athlete_id=athlete_id,
            prediction_type="performance_forecast",
            predicted_value=f"{pred_val:.2f} s",
            confidence_score=nominal_coverage,
            explanation_json=explanation,
            created_at=datetime.now(timezone.utc),
        )
        db.add(prediction_record)
        db.commit()

        return {
            "status": "success",
            "athlete_id": str(athlete_id),
            "metric_code": target_metric_code,
            "is_prediction_available": True,
            "predicted_value": pred_val,
            "unit": "s",
            "confidence_interval": ci,
            "nominal_coverage": nominal_coverage,
            "conformal_margin_s": explanation.get("conformal_margin_s", 0.0732),
            "model_version": self._version_tag,
            "dataset_version": "ds-v1.0.0-20261125",
            "model_name": "SprintTrajectoryForecaster",
            "task_type": "regression",
            "explanation": explanation,
            "prediction_id": str(prediction_record.id),
            "created_at": prediction_record.created_at.isoformat()
        }


# Singleton instance
inference_service = InferenceService()
