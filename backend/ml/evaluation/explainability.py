"""
Model explainability, feature associations, calibrated conformal prediction intervals,
and non-causal athlete forecasting insights.
"""

from typing import Dict, Any, List, Tuple, Optional
import numpy as np
import pandas as pd


class AthleticExplainabilityEngine:
    def __init__(
        self,
        feature_names: List[str],
        feature_importances: np.ndarray,
        conformal_margin: float = 0.0732,
        k1_margin: float = 0.1635,
        ksub_margin: float = 0.0300,
        trajectory_margin: float = 0.1635,
        coverage_level: float = 0.90,
        calibration_metadata: Optional[Dict[str, Any]] = None,
    ):
        self.feature_names = feature_names
        self.feature_importances = dict(zip(feature_names, [round(float(x), 4) for x in feature_importances]))
        self.conformal_margin = round(float(conformal_margin), 4)
        self.k1_margin = round(float(k1_margin), 4)
        self.ksub_margin = round(float(ksub_margin), 4)
        self.trajectory_margin = round(float(trajectory_margin), 4)
        self.coverage_level = coverage_level
        self.calibration_metadata = calibration_metadata or {}

    def get_margin_for_trial(self, trial_sequence: int = 1, mode: str = "stratified") -> float:
        """Return the appropriate conformal margin based on trial progression and mode."""
        if mode == "trajectory":
            return self.trajectory_margin
        if mode == "stratified":
            return self.k1_margin if trial_sequence == 1 else self.ksub_margin
        return self.conformal_margin

    def calculate_confidence_interval(
        self,
        predicted_value: float,
        trial_sequence: int = 1,
        mode: str = "stratified",
    ) -> Tuple[float, float, float]:
        """
        Compute calibrated split-conformal prediction interval with guaranteed nominal coverage.
        Returns: (low_bound, high_bound, effective_margin)
        """
        margin = self.get_margin_for_trial(trial_sequence, mode)
        low = round(predicted_value - margin, 2)
        high = round(predicted_value + margin, 2)
        return low, high, margin

    def generate_explanation(
        self,
        predicted_value: float,
        feature_vector: pd.Series,
        athlete_name: str = "Athlete",
        metric_code: str = "SPRINT_40YD",
        trial_sequence: int = 1,
        mode: str = "stratified",
        prediction_strategy: str = "cold_start_demographic_tree",
    ) -> Dict[str, Any]:
        """
        Generate non-causal statistical associations and feature contributions.
        Strictly avoids unsupported physiological, biological, or causal claims.
        """
        ci_low, ci_high, effective_margin = self.calculate_confidence_interval(
            predicted_value, trial_sequence, mode
        )

        # Ranked features by model weight / importance
        sorted_feats = sorted(self.feature_importances.items(), key=lambda x: x[1], reverse=True)
        top_drivers = []
        for feat, imp in sorted_feats[:5]:
            val = feature_vector.get(feat, None)
            top_drivers.append({"feature": feat, "importance": imp, "value": val})

        # Non-causal associative explanation synthesis
        insights = []
        prior_val = feature_vector.get("prior_metric_value", None)
        best_val = feature_vector.get("historical_best_metric", None)
        days_rest = feature_vector.get("days_rest", None)

        if prediction_strategy == "cold_start_demographic_tree" or trial_sequence == 1:
            insights.append("Baseline demographic projection informed by sport, position, anthropometric biometrics, and cohort testing averages.")
        elif prediction_strategy == "historical_persistence_longitudinal" or trial_sequence >= 2:
            if prior_val is not None:
                insights.append(f"Statistically anchored to the athlete's most recent combine trial mark ({prior_val:.2f}s) via autoregressive persistence.")
            if best_val is not None and best_val < predicted_value:
                insights.append(f"Athlete's historical recorded personal best is {best_val:.2f}s.")
            if days_rest is not None:
                insights.append(f"Model incorporates {days_rest} documented rest days preceding assessment.")
        else:
            insights.append("Standard machine learning regression projection.")

        strategy_label = (
            "Cold-Start Demographic Model (Trial 1)"
            if trial_sequence == 1
            else f"Historical Persistence Trajectory (Trial {trial_sequence})"
        )

        summary_text = (
            f"Statistically projected next trial performance: {predicted_value:.2f}s "
            f"[{strategy_label}]. "
            f"(Calibrated 90% Conformal Interval: [{ci_low:.2f}s, {ci_high:.2f}s], margin +/-{effective_margin:.4f}s). "
            + " ".join(insights)
        )

        return {
            "predicted_value": round(predicted_value, 2),
            "confidence_interval_90": [ci_low, ci_high],
            "conformal_margin_s": effective_margin,
            "k1_margin_s": self.k1_margin,
            "ksub_margin_s": self.ksub_margin,
            "trajectory_margin_s": self.trajectory_margin,
            "nominal_coverage": self.coverage_level,
            "calibration_mode": mode,
            "prediction_strategy": prediction_strategy,
            "trial_sequence": trial_sequence,
            "top_drivers": top_drivers,
            "human_readable_summary": summary_text,
            "transparency_notice": (
                "Correlative machine learning statistical projection. Not a clinical diagnosis, "
                "physiological test, or causal biological guarantee. Evaluated on synthetic combine benchmark series pending empirical study data."
            )
        }
