"""
Backend Inference Service for Machine Learning Models.
Manages model loading, athlete feature extraction, prediction execution,
explainability generation, and audit logging into PostgreSQL.
"""

import os
import uuid
import time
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
        default_path = (
            "backend/ml/artifacts/champion_model_v2.joblib"
            if os.path.exists("backend/ml/artifacts/champion_model_v2.joblib")
            else "backend/ml/artifacts/champion_model_v1.joblib"
        )
        self.artifact_path = artifact_path or default_path
        self._package: Optional[Dict[str, Any]] = None
        self._model = None
        self._feature_pipeline = None
        self._explainer = None
        self._version_id: Optional[uuid.UUID] = None
        self._version_tag = "v2.0.0"

    def load_model(self, db: Optional[Session] = None, force_reload: bool = False):
        """Load model artifact from disk and sync version ID with database."""
        target_path = self.artifact_path

        if db:
            active_ver = db.scalars(
                select(MLModelVersion).where(MLModelVersion.is_active == True).order_by(desc(MLModelVersion.trained_at))
            ).first()
            if active_ver and active_ver.model_artifact_path:
                normalized_db_path = active_ver.model_artifact_path.replace("\\", "/")
                if os.path.exists(normalized_db_path):
                    target_path = normalized_db_path
                self._version_id = active_ver.id
                self._version_tag = active_ver.version_tag
            elif not active_ver:
                # Seed registered champion model into current database
                model_entry = db.scalars(select(MLModel).where(MLModel.name == "SprintTrajectoryForecaster")).first()
                if not model_entry:
                    model_entry = MLModel(
                        name="SprintTrajectoryForecaster",
                        task_type="regression",
                        description="Experimental benchmark prototype trained on synthetic athletic combine data. Not validated for clinical or contract-binding scouting decisions."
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

        if self._package is None or force_reload or self.artifact_path != target_path:
            self.artifact_path = target_path
            if not os.path.exists(self.artifact_path):
                raise FileNotFoundError(f"Champion model artifact not found at: {self.artifact_path}")
            self._package = joblib.load(self.artifact_path)
            self._model = self._package["model"]
            self._feature_pipeline = self._package["feature_pipeline"]
            self._explainer = self._package["explainer"]
            self._version_tag = self._package.get("version_tag", self._version_tag)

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

        # Dual-Path feature extraction:
        # Case 1: Cold start (0 recorded trials) -> Construct trial_sequence=1 demographic baseline
        # Case 2: Longitudinal progression (>=1 recorded trials) -> Construct trial_sequence=len+1 with prior marks
        if len(relevant_records) == 0:
            trial_seq = 1
            prior_val = None
            hist_mean = None
            hist_best = None
            days_since_first = 0.0
            days_since_prior = 0.0
            msg = "Cold-start demographic profile available (Trial 1)."
        else:
            vals = [r.metric_value for r in relevant_records]
            trial_seq = len(vals) + 1
            prior_val = vals[-1]
            hist_mean = round(sum(vals) / len(vals), 3)
            hist_best = min(vals)  # lower is better for sprint
            days_since_first = (relevant_records[-1].test_date - relevant_records[0].test_date).total_seconds() / 86400.0 if len(relevant_records) >= 1 else 0.0
            days_since_prior = (relevant_records[-1].test_date - relevant_records[-2].test_date).total_seconds() / 86400.0 if len(relevant_records) >= 2 else 45.0
            msg = f"Longitudinal history available ({len(relevant_records)} prior combine trials)."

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
        return df_single, True, msg

    def predict(
        self,
        athlete_id: uuid.UUID,
        db: Session,
        target_metric_code: str = "SPRINT_40YD",
        custom_input: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Execute task-specific dual-path inference with conformal calibration
        and persist prediction audit record in PostgreSQL.
        """
        start_time = time.perf_counter()
        prediction_strategy = "unknown"

        try:
            self.load_model(db)

            # 1. Extract features or use custom feature override
            if custom_input:
                df_input = pd.DataFrame([custom_input])
                has_data = True
                msg = "Custom feature payload supplied."
            else:
                df_input, has_data, msg = self.extract_features_for_athlete(athlete_id, db, target_metric_code)

            if not has_data:
                try:
                    from backend.app.core.metrics import ML_INFERENCE_REQUESTS_TOTAL
                    ML_INFERENCE_REQUESTS_TOTAL.labels(
                        model_name="SprintTrajectoryForecaster",
                        model_version=self._version_tag,
                        prediction_strategy="none",
                        status="insufficient_data",
                    ).inc()
                except Exception:
                    pass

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
                    "required_action": "Complete athlete profile biometrics or log verified performance marks."
                }

            # 2. Prepare X matrix
            df_feat = self._feature_pipeline.transform_records(df_input)
            X, _ = self._feature_pipeline.prepare_xy(df_feat, is_training=False)

            # 3. Determine trial sequence and task-specific dual-path strategy
            prior_val = df_input.get("prior_metric_value", pd.Series([None])).iloc[0]
            if "trial_sequence" in df_input.columns and not pd.isna(df_input["trial_sequence"].iloc[0]):
                trial_seq = int(df_input["trial_sequence"].iloc[0])
            else:
                trial_seq = 2 if prior_val is not None and not pd.isna(prior_val) else 1

            # Check requested calibration mode (stratified or trajectory)
            cal_mode = "stratified"
            if custom_input and custom_input.get("calibration_mode") == "trajectory":
                cal_mode = "trajectory"

            if prior_val is None or pd.isna(prior_val):
                # Objective A: Cold-start demographic non-linear tree model
                prediction_strategy = "cold_start_demographic_tree"
                raw_pred = float(self._model.predict(X)[0])
                cal_method = "split_conformal_stratified_cold_start" if cal_mode == "stratified" else "split_conformal_simultaneous_trajectory"
            else:
                # Objective B: Repeat trial historical persistence (strictly superior to tree models)
                prediction_strategy = "historical_persistence_longitudinal"
                raw_pred = float(prior_val)
                cal_method = "split_conformal_stratified_persistence" if cal_mode == "stratified" else "split_conformal_simultaneous_trajectory"

            pred_val = round(raw_pred, 2)

            # 4. Explainability & Stratified Conformal Confidence Interval
            row_series = X.iloc[0]
            explanation = self._explainer.generate_explanation(
                predicted_value=pred_val,
                feature_vector=row_series,
                metric_code=target_metric_code,
                trial_sequence=trial_seq,
                mode=cal_mode,
                prediction_strategy=prediction_strategy,
            )

            ci = explanation["confidence_interval_90"]
            nominal_coverage = explanation.get("nominal_coverage", 0.90)
            conformal_margin = explanation.get("conformal_margin_s", 0.0300)

            # 5. Persist prediction in PostgreSQL (ml_predictions table ONLY, never performance_metrics)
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

            # Record Prometheus metrics for successful inference
            duration_s = time.perf_counter() - start_time
            try:
                from backend.app.core.metrics import (
                    ML_INFERENCE_REQUESTS_TOTAL,
                    ML_INFERENCE_DURATION_SECONDS,
                )
                ML_INFERENCE_REQUESTS_TOTAL.labels(
                    model_name="SprintTrajectoryForecaster",
                    model_version=self._version_tag,
                    prediction_strategy=prediction_strategy,
                    status="success",
                ).inc()
                ML_INFERENCE_DURATION_SECONDS.labels(
                    model_name="SprintTrajectoryForecaster",
                    model_version=self._version_tag,
                    prediction_strategy=prediction_strategy,
                ).observe(duration_s)
            except Exception:
                pass

            return {
                "status": "success",
                "athlete_id": str(athlete_id),
                "metric_code": target_metric_code,
                "is_prediction_available": True,
                "predicted_value": pred_val,
                "unit": "s",
                "confidence_interval": ci,
                "nominal_coverage": nominal_coverage,
                "conformal_margin_s": conformal_margin,
                "k1_margin_s": explanation.get("k1_margin_s", getattr(self._explainer, "k1_margin", 0.1743)),
                "ksub_margin_s": explanation.get("ksub_margin_s", getattr(self._explainer, "ksub_margin", 0.0400)),
                "trajectory_margin_s": explanation.get("trajectory_margin_s", getattr(self._explainer, "trajectory_margin", 0.1743)),
                "prediction_strategy": prediction_strategy,
                "trial_sequence": trial_seq,
                "calibration_method": cal_method,
                "calibration_mode": cal_mode,
                "model_version": self._version_tag,
                "dataset_version": self._package.get("dataset_version", "ds-v2.0.0-phase5-consolidated"),
                "training_data_provenance": "open_athletics_combine_synthetic_benchmark",
                "experimental_designation": "EXPERIMENTAL_BENCHMARK_PROTOTYPE",
                "frequentist_coverage_notice": (
                    f"Prediction interval [{ci[0]:.2f}s, {ci[1]:.2f}s] derived via split conformal inference "
                    f"with nominal {int(nominal_coverage * 100)}% frequentist coverage under exchangeability assumptions."
                ),
                "disclaimer": (
                    "Correlative machine learning statistical projection. Not a clinical diagnosis, "
                    "physiological test, or causal biological guarantee. Evaluated on synthetic combine benchmark series pending empirical study data."
                ),
                "model_name": "SprintTrajectoryForecaster",
                "task_type": "regression",
                "explanation": explanation,
                "prediction_id": str(prediction_record.id),
                "created_at": prediction_record.created_at.isoformat()
            }
        except Exception as exc:
            try:
                from backend.app.core.metrics import (
                    ML_INFERENCE_REQUESTS_TOTAL,
                    ML_INFERENCE_ERRORS_TOTAL,
                )
                ML_INFERENCE_REQUESTS_TOTAL.labels(
                    model_name="SprintTrajectoryForecaster",
                    model_version=self._version_tag,
                    prediction_strategy=prediction_strategy,
                    status="error",
                ).inc()
                ML_INFERENCE_ERRORS_TOTAL.labels(
                    model_name="SprintTrajectoryForecaster",
                    model_version=self._version_tag,
                    error_type=exc.__class__.__name__,
                ).inc()
            except Exception:
                pass
            raise exc


# Singleton instance
inference_service = InferenceService()
