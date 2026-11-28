"""
Feature engineering pipeline for athletic trajectory forecasting.
Enforces zero future leakage and athlete-disjoint group partitioning.
"""

import os
import json
import numpy as np
import pandas as pd
from typing import Tuple, List, Dict, Any
from sklearn.model_selection import GroupShuffleSplit


NUMERICAL_FEATURES = [
    "age",
    "height_cm",
    "weight_kg",
    "bmi",
    "trial_sequence",
    "days_since_first_trial",
    "days_since_prior_trial",
    "days_rest",
    "prior_metric_value",
    "historical_mean_metric",
    "historical_best_metric",
    "metric_delta_prior",
    "is_first_trial",
]

CATEGORICAL_FEATURES = ["sport", "position", "gender"]
TARGET_COL = "target_metric_value"


class FeaturePipeline:
    def __init__(self, random_seed: int = 42):
        self.random_seed = random_seed
        self.feature_names: List[str] = []
        self.sport_categories: List[str] = []
        self.position_categories: List[str] = []
        self.training_cohort_means: Dict[Tuple[str, str], float] = {}
        self.training_global_mean: float = 4.60

    def fit_cohort_baselines(self, df_train: pd.DataFrame):
        """Fit demographic cohort baselines strictly on training partition."""
        grouped = df_train.groupby(["sport", "position"])[TARGET_COL].mean().to_dict()
        self.training_cohort_means = grouped
        self.training_global_mean = float(df_train[TARGET_COL].mean())

    def transform_records(self, df_raw: pd.DataFrame) -> pd.DataFrame:
        """
        Transform longitudinal records into a feature DataFrame with strict causality.
        Guarantees ZERO target leakage: first-trial missing priors are imputed
        strictly using training-set cohort statistics or population baseline,
        NEVER the target_metric_value.
        """
        df = df_raw.copy()
        
        if "athlete_uuid" not in df.columns:
            df["athlete_uuid"] = "inference_subject"
        if "trial_sequence" not in df.columns:
            df["trial_sequence"] = 1
        if "prior_metric_value" not in df.columns:
            df["prior_metric_value"] = np.nan
        if "historical_mean_metric" not in df.columns:
            df["historical_mean_metric"] = np.nan
        if "historical_best_metric" not in df.columns:
            df["historical_best_metric"] = np.nan
        if "days_since_prior_trial" not in df.columns:
            df["days_since_prior_trial"] = 0.0
        if "days_since_first_trial" not in df.columns:
            df["days_since_first_trial"] = 0.0
        if "bmi" not in df.columns:
            if "height_cm" in df.columns and "weight_kg" in df.columns:
                h_m = df["height_cm"] / 100.0
                df["bmi"] = (df["weight_kg"] / (h_m * h_m)).round(1)
            else:
                df["bmi"] = 24.0
        if "days_rest" not in df.columns:
            df["days_rest"] = 7.0

        # Sort chronologically within athlete
        df = df.sort_values(by=["athlete_uuid", "trial_sequence"]).reset_index(drop=True)

        # Flag first trials
        df["is_first_trial"] = df["prior_metric_value"].isna().astype(int)

        # Impute missing prior metrics for first trials using training cohort statistics
        imputed_priors = []
        for _, row in df.iterrows():
            if pd.isna(row["prior_metric_value"]):
                key = (row.get("sport", ""), row.get("position", ""))
                fallback = self.training_cohort_means.get(key, self.training_global_mean)
                imputed_priors.append(fallback)
            else:
                imputed_priors.append(row["prior_metric_value"])

        df["prior_metric_value"] = imputed_priors
        df["historical_mean_metric"] = df["historical_mean_metric"].fillna(df["prior_metric_value"])
        df["historical_best_metric"] = df["historical_best_metric"].fillna(df["prior_metric_value"])
        df["days_since_prior_trial"] = df["days_since_prior_trial"].fillna(0.0)

        # Compute delta prior strictly from prior trials
        df["metric_delta_prior"] = 0.0
        for i in range(1, len(df)):
            if df.loc[i, "athlete_uuid"] == df.loc[i - 1, "athlete_uuid"] and df.loc[i, "is_first_trial"] == 0:
                df.loc[i, "metric_delta_prior"] = round(df.loc[i, "prior_metric_value"] - df.loc[i - 1, "prior_metric_value"], 3)

        return df

    def split_data(
        self, df: pd.DataFrame, train_ratio: float = 0.70, val_ratio: float = 0.15, test_ratio: float = 0.15
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Partition dataset into train, validation, and holdout test splits
        grouped strictly by athlete_uuid to ensure ZERO athlete overlap.
        """
        assert abs((train_ratio + val_ratio + test_ratio) - 1.0) < 1e-5, "Split ratios must sum to 1.0"

        unique_athletes = df["athlete_uuid"].unique()
        rng = np.random.RandomState(self.random_seed)
        shuffled = rng.permutation(unique_athletes)

        n_total = len(unique_athletes)
        n_train = int(n_total * train_ratio)
        n_val = int(n_total * val_ratio)

        train_athletes = set(shuffled[:n_train])
        val_athletes = set(shuffled[n_train : n_train + n_val])
        test_athletes = set(shuffled[n_train + n_val :])

        # Assert no overlap
        assert len(train_athletes.intersection(val_athletes)) == 0, "Athlete overlap between train and val!"
        assert len(train_athletes.intersection(test_athletes)) == 0, "Athlete overlap between train and test!"
        assert len(val_athletes.intersection(test_athletes)) == 0, "Athlete overlap between val and test!"

        df_train = df[df["athlete_uuid"].isin(train_athletes)].copy().reset_index(drop=True)
        df_val = df[df["athlete_uuid"].isin(val_athletes)].copy().reset_index(drop=True)
        df_test = df[df["athlete_uuid"].isin(test_athletes)].copy().reset_index(drop=True)

        return df_train, df_val, df_test

    def split_data_4way(
        self,
        df: pd.DataFrame,
        n_fit: int = 137,
        n_sel: int = 37,
        n_cal: int = 37,
        n_eval: int = 39,
    ) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        """
        Partition dataset into fitting (137 athletes), selection (37 athletes),
        calibration (37 athletes), and retrospective evaluation (39 athletes) splits
        grouped strictly by athlete_uuid to guarantee ZERO athlete overlap.
        """
        unique_athletes = df["athlete_uuid"].unique()
        assert len(unique_athletes) == n_fit + n_sel + n_cal + n_eval, "Athlete counts do not sum to total unique athletes"

        rng = np.random.RandomState(self.random_seed)
        shuffled = rng.permutation(unique_athletes)

        fit_athletes = set(shuffled[:n_fit])
        sel_athletes = set(shuffled[n_fit : n_fit + n_sel])
        cal_athletes = set(shuffled[n_fit + n_sel : n_fit + n_sel + n_cal])
        eval_athletes = set(shuffled[n_fit + n_sel + n_cal :])

        # Assert pairwise disjointness
        assert len(fit_athletes.intersection(sel_athletes)) == 0, "Athlete overlap between fit and sel!"
        assert len(fit_athletes.intersection(cal_athletes)) == 0, "Athlete overlap between fit and cal!"
        assert len(fit_athletes.intersection(eval_athletes)) == 0, "Athlete overlap between fit and eval!"
        assert len(sel_athletes.intersection(cal_athletes)) == 0, "Athlete overlap between sel and cal!"
        assert len(sel_athletes.intersection(eval_athletes)) == 0, "Athlete overlap between sel and eval!"
        assert len(cal_athletes.intersection(eval_athletes)) == 0, "Athlete overlap between cal and eval!"

        df_fit = df[df["athlete_uuid"].isin(fit_athletes)].copy().reset_index(drop=True)
        df_sel = df[df["athlete_uuid"].isin(sel_athletes)].copy().reset_index(drop=True)
        df_cal = df[df["athlete_uuid"].isin(cal_athletes)].copy().reset_index(drop=True)
        df_eval = df[df["athlete_uuid"].isin(eval_athletes)].copy().reset_index(drop=True)

        return df_fit, df_sel, df_cal, df_eval

    def prepare_xy(self, df: pd.DataFrame, is_training: bool = False) -> Tuple[pd.DataFrame, pd.Series]:
        """
        Encode categorical features and return X matrix and y target series.
        """
        # One-hot encode categoricals
        X_num = df[NUMERICAL_FEATURES].copy()
        
        # Build one-hot encoding
        X_cat = pd.get_dummies(df[CATEGORICAL_FEATURES], drop_first=False, dtype=float)
        
        if is_training:
            self.feature_names = list(X_num.columns) + list(X_cat.columns)
            X = pd.concat([X_num, X_cat], axis=1)
        else:
            # Align columns with training feature set
            X_combined = pd.concat([X_num, X_cat], axis=1)
            # Add missing columns with 0
            for col in self.feature_names:
                if col not in X_combined.columns:
                    X_combined[col] = 0.0
            # Retain only training columns in identical order
            X = X_combined[self.feature_names].copy()

        y = df[TARGET_COL].copy() if TARGET_COL in df.columns else None
        return X, y
