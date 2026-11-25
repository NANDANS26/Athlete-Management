"""
Tree-based machine learning architectures for athletic trajectory forecasting.
Includes:
1. Random Forest Regressor
2. Gradient Boosting Regressor
"""

from typing import Dict, Any, Optional
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor


class RandomForestModel:
    def __init__(self, n_estimators: int = 150, max_depth: int = 6, min_samples_split: int = 4, random_state: int = 42):
        self.name = "RandomForestRegressor"
        self.params = {
            "n_estimators": n_estimators,
            "max_depth": max_depth,
            "min_samples_split": min_samples_split,
            "random_state": random_state
        }
        self.model = RandomForestRegressor(**self.params)

    def fit(self, X: pd.DataFrame, y: pd.Series):
        self.model.fit(X, y)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self.model.predict(X)

    @property
    def feature_importances_(self):
        return self.model.feature_importances_


class GradientBoostingModel:
    def __init__(
        self,
        n_estimators: int = 120,
        learning_rate: float = 0.05,
        max_depth: int = 4,
        subsample: float = 0.85,
        random_state: int = 42,
    ):
        self.name = "GradientBoostingRegressor"
        self.params = {
            "n_estimators": n_estimators,
            "learning_rate": learning_rate,
            "max_depth": max_depth,
            "subsample": subsample,
            "random_state": random_state
        }
        self.model = GradientBoostingRegressor(**self.params)

    def fit(self, X: pd.DataFrame, y: pd.Series):
        self.model.fit(X, y)

    def predict(self, X: pd.DataFrame) -> np.ndarray:
        return self.model.predict(X)

    @property
    def feature_importances_(self):
        return self.model.feature_importances_
