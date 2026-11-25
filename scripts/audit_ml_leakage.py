"""
Deep audit script to inspect leakage, model selection, and prediction interval coverage.
"""

import sys
sys.path.insert(0, ".")
import pandas as pd
import numpy as np
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor

from backend.ml.features.pipeline import FeaturePipeline
from backend.ml.models.baselines import PersistenceBaseline, CohortMeanBaseline, RidgeRegressionModel
from backend.ml.models.tree_models import RandomForestModel, GradientBoostingModel
from backend.ml.evaluation.metrics import calculate_metrics

df_raw = pd.read_csv('backend/ml/data/processed/validated_longitudinal_dataset.csv')
fp = FeaturePipeline(random_seed=42)

# Check leakage in current pipeline
df_curr = fp.transform_records(df_raw)
df_train, df_val, df_test = fp.split_data(df_curr)

print("=== CURRENT IMPLEMENTATION (WITH LEAKAGE ON FIRST TRIALS) ===")
X_train, y_train = fp.prepare_xy(df_train, is_training=True)
X_val, y_val = fp.prepare_xy(df_val, is_training=False)
X_test, y_test = fp.prepare_xy(df_test, is_training=False)

# Let's inspect first trials in test set
is_first_test = df_test["is_first_trial"] == 1
print(f"Test set total: {len(df_test)}, first trials: {is_first_test.sum()}, subsequent trials: {(~is_first_test).sum()}")

# Evaluate Ridge
ridge = RidgeRegressionModel(alpha=1.0)
ridge.fit(X_train, y_train)
y_pred_val_ridge = ridge.predict(X_val)
y_pred_test_ridge = ridge.predict(X_test)
print("\nRidge Val:", calculate_metrics(y_val.values, y_pred_val_ridge))
print("Ridge Test (All):", calculate_metrics(y_test.values, y_pred_test_ridge))
print("Ridge Test (First trials only):", calculate_metrics(y_test[is_first_test].values, y_pred_test_ridge[is_first_test]))
print("Ridge Test (Subsequent trials only):", calculate_metrics(y_test[~is_first_test].values, y_pred_test_ridge[~is_first_test]))

# Evaluate Gradient Boosting
gb = GradientBoostingModel(n_estimators=120, learning_rate=0.05, max_depth=4, subsample=0.85, random_state=42)
gb.fit(X_train, y_train)
y_pred_val_gb = gb.predict(X_val)
y_pred_test_gb = gb.predict(X_test)
print("\nGradient Boosting Val:", calculate_metrics(y_val.values, y_pred_val_gb))
print("Gradient Boosting Test (All):", calculate_metrics(y_test.values, y_pred_test_gb))
print("Gradient Boosting Test (First trials only):", calculate_metrics(y_test[is_first_test].values, y_pred_test_gb[is_first_test]))
print("Gradient Boosting Test (Subsequent trials only):", calculate_metrics(y_test[~is_first_test].values, y_pred_test_gb[~is_first_test]))

# Evaluate Persistence
pers = PersistenceBaseline()
pers.fit(X_train, y_train)
y_pred_test_pers = pers.predict(X_test)
print("\nPersistence Test (All):", calculate_metrics(y_test.values, y_pred_test_pers))
print("Persistence Test (First trials only):", calculate_metrics(y_test[is_first_test].values, y_pred_test_pers[is_first_test]))
print("Persistence Test (Subsequent trials only):", calculate_metrics(y_test[~is_first_test].values, y_pred_test_pers[~is_first_test]))
