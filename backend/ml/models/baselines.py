"""
Baseline models for athletic performance forecasting.
Includes:
1. Persistence Baseline (predicts previous trial value)
2. Cohort Mean/Median Baseline (predicts group mean by sport/position)
3. Classical Regularized Linear Model (Ridge Regression)
"""

import numpy as np
import pandas as pd
from typing import Dict, Any, Optional
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler


class PersistenceBaseline:
    """Predicts the athlete's most recent observed metric value."""
    def __init__(self, fallback_value: float = 4.60):
        self.name = "PersistenceBaseline (Naive)"
        self.fallback_value = fallback_value

    def fit(self, X: pd.DataFrame, y: pd.Series):
        pass

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        if "prior_metric_value" in X.columns:
            preds = X["prior_metric_value"].fillna(self.fallback_value).values
            return preds
        return np.full(len(X), self.fallback_value)


class CohortMeanBaseline:
    """Predicts historical mean by sport and position cohort."""
    def __init__(self, global_mean: float = 4.60):
        self.name = "CohortMeanBaseline (Statistical)"
        self.global_mean = global_mean
        self.cohort_means: Dict[str, float] = {}

    def fit(self, df_train: pd.DataFrame, target_col: str = "target_metric_value"):
        grouped = df_train.groupby(["sport", "position"])[target_col].mean().to_dict()
        self.cohort_means = {f"{k[0]}_{k[1]}": v for k, v in grouped.items()}
        self.global_mean = float(df_train[target_col].mean())

    def predict(self, df_eval: pd.DataFrame) -> np.ndarray:
        preds = []
        for _, row in df_eval.iterrows():
            k = f"{row.get('sport', '')}_{row.get('position', '')}"
            preds.append(self.cohort_means.get(k, self.global_mean))
        return np.array(preds)


class RidgeRegressionModel:
    """Classical Regularized Linear Model."""
    def __init__(self, alpha: float = 1.0):
        self.name = "RidgeRegression (Linear Baseline)"
        self.alpha = alpha
        self.scaler = StandardScaler()
        self.model = Ridge(alpha=alpha, random_state=42)

    def fit(self, X: pd.DataFrame, y: pd.Series):
        X_scaled = self.scaler.fit_transform(X)
        self.model.fit(X_scaled, y)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled)
