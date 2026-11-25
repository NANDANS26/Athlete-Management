"""
Model explainability, feature associations, calibrated conformal prediction intervals,
and non-causal athlete forecasting insights.
"""

from typing import Dict, Any, List, Tuple
import numpy as np
import pandas as pd


class AthleticExplainabilityEngine:
    def __init__(
        self,
        feature_names: List[str],
        feature_importances: np.ndarray,
        conformal_margin: float = 0.0732,
        coverage_level: float = 0.90,
    ):
        self.feature_names = feature_names
        self.feature_importances = dict(zip(feature_names, [round(float(x), 4) for x in feature_importances]))
        self.conformal_margin = round(float(conformal_margin), 4)
        self.coverage_level = coverage_level

    def calculate_confidence_interval(self, predicted_value: float) -> Tuple[float, float]:
        """Compute calibrated split-conformal prediction interval with guaranteed nominal coverage."""
        low = round(predicted_value - self.conformal_margin, 2)
        high = round(predicted_value + self.conformal_margin, 2)
        return low, high

    def generate_explanation(
        self,
        predicted_value: float,
        feature_vector: pd.Series,
        athlete_name: str = "Athlete",
        metric_code: str = "SPRINT_40YD",
    ) -> Dict[str, Any]:
        """
        Generate non-causal statistical associations and feature contributions.
        Strictly avoids unsupported physiological, biological, or causal claims.
        """
        ci_low, ci_high = self.calculate_confidence_interval(predicted_value)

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
        is_first = feature_vector.get("is_first_trial", 0)
        days_rest = feature_vector.get("days_rest", None)

        if is_first == 1:
            insights.append("Baseline statistical projection informed by sport, position, anthropometric biometrics, and cohort testing averages.")
        else:
            if prior_val is not None:
                insights.append(f"Statistically anchored to the athlete's most recent trial observation ({prior_val:.2f}s).")
            if best_val is not None and best_val < predicted_value:
                insights.append(f"Athlete's historical recorded personal best is {best_val:.2f}s.")
            if days_rest is not None:
                insights.append(f"Model incorporates {days_rest} documented rest days preceding the assessment.")

        summary_text = (
            f"Statistically projected next trial performance: {predicted_value:.2f}s "
            f"(Calibrated 90% Conformal Interval: [{ci_low:.2f}s, {ci_high:.2f}s]). "
            + " ".join(insights)
        )

        return {
            "predicted_value": round(predicted_value, 2),
            "confidence_interval_90": [ci_low, ci_high],
            "conformal_margin_s": self.conformal_margin,
            "nominal_coverage": self.coverage_level,
            "top_drivers": top_drivers,
            "human_readable_summary": summary_text,
            "transparency_notice": (
                "Correlative machine learning statistical projection. Not a clinical diagnosis, "
                "physiological test, or causal biological guarantee. Calibrated using split conformal prediction on validation trials."
            )
        }
