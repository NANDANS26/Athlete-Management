"""
Audit script evaluating clean, leakage-free imputation using training-set cohort statistics.
"""

import sys
sys.path.insert(0, ".")
import pandas as pd
import numpy as np

from backend.ml.features.pipeline import NUMERICAL_FEATURES, CATEGORICAL_FEATURES, TARGET_COL
from backend.ml.evaluation.metrics import calculate_metrics

df_raw = pd.read_csv('backend/ml/data/processed/validated_longitudinal_dataset.csv')

# Split athletes into train (70%), val (15%), test (15%) FIRST
unique_athletes = df_raw["athlete_uuid"].unique()
rng = np.random.RandomState(42)
shuffled = rng.permutation(unique_athletes)

n_total = len(unique_athletes)
n_train = int(n_total * 0.70)
n_val = int(n_total * 0.15)

train_aths = set(shuffled[:n_train])
val_aths = set(shuffled[n_train:n_train+n_val])
test_aths = set(shuffled[n_train+n_val:])

df_train_raw = df_raw[df_raw["athlete_uuid"].isin(train_aths)].copy().reset_index(drop=True)
df_val_raw = df_raw[df_raw["athlete_uuid"].isin(val_aths)].copy().reset_index(drop=True)
df_test_raw = df_raw[df_raw["athlete_uuid"].isin(test_aths)].copy().reset_index(drop=True)

# Calculate cohort statistics STRICTLY on training split
global_train_mean = float(df_train_raw["target_metric_value"].mean())
cohort_train_means = df_train_raw.groupby(["sport", "position"])["target_metric_value"].mean().to_dict()

def clean_transform(df_subset, cohort_means, global_mean):
    df = df_subset.copy().sort_values(by=["athlete_uuid", "trial_sequence"]).reset_index(drop=True)
    df["is_first_trial"] = df["prior_metric_value"].isna().astype(int)
    
    # Clean imputation using TRAINING cohort statistics (NO target leakage!)
    imputed_priors = []
    for idx, row in df.iterrows():
        if pd.isna(row["prior_metric_value"]):
            sp = (row["sport"], row["position"])
            imputed_priors.append(cohort_means.get(sp, global_mean))
        else:
            imputed_priors.append(row["prior_metric_value"])
            
    df["prior_metric_value"] = imputed_priors
    df["historical_mean_metric"] = df["historical_mean_metric"].fillna(df["prior_metric_value"])
    df["historical_best_metric"] = df["historical_best_metric"].fillna(df["prior_metric_value"])
    df["days_since_prior_trial"] = df["days_since_prior_trial"].fillna(0.0)
    
    df["metric_delta_prior"] = 0.0
    for i in range(1, len(df)):
        if df.loc[i, "athlete_uuid"] == df.loc[i-1, "athlete_uuid"] and df.loc[i, "is_first_trial"] == 0:
            df.loc[i, "metric_delta_prior"] = round(df.loc[i, "prior_metric_value"] - df.loc[i-1, "prior_metric_value"], 3)
            
    return df

clean_train = clean_transform(df_train_raw, cohort_train_means, global_train_mean)
clean_val = clean_transform(df_val_raw, cohort_train_means, global_train_mean)
clean_test = clean_transform(df_test_raw, cohort_train_means, global_train_mean)

# Prepare matrices
X_train_num = clean_train[NUMERICAL_FEATURES].copy()
X_train_cat = pd.get_dummies(clean_train[CATEGORICAL_FEATURES], drop_first=False, dtype=float)
X_train = pd.concat([X_train_num, X_train_cat], axis=1)
feature_cols = list(X_train.columns)
y_train = clean_train[TARGET_COL]

def prep(df_c):
    X_num = df_c[NUMERICAL_FEATURES].copy()
    X_cat = pd.get_dummies(df_c[CATEGORICAL_FEATURES], drop_first=False, dtype=float)
    X = pd.concat([X_num, X_cat], axis=1)
    for col in feature_cols:
        if col not in X.columns:
            X[col] = 0.0
    return X[feature_cols].copy(), df_c[TARGET_COL]

X_val, y_val = prep(clean_val)
X_test, y_test = prep(clean_test)

# Compare models on validation split
from sklearn.linear_model import Ridge
from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
from sklearn.preprocessing import StandardScaler

scaler = StandardScaler()
X_train_scaled = scaler.fit_transform(X_train)
X_val_scaled = scaler.transform(X_val)
X_test_scaled = scaler.transform(X_test)

# 1. Persistence on clean data
val_first = clean_val["is_first_trial"] == 1
test_first = clean_test["is_first_trial"] == 1

pred_val_pers = clean_val["prior_metric_value"].values
pred_test_pers = clean_test["prior_metric_value"].values

# 2. Ridge
ridge = Ridge(alpha=1.0, random_state=42)
ridge.fit(X_train_scaled, y_train)
pred_val_ridge = ridge.predict(X_val_scaled)
pred_test_ridge = ridge.predict(X_test_scaled)

# 3. Random Forest
rf = RandomForestRegressor(n_estimators=150, max_depth=6, random_state=42)
rf.fit(X_train, y_train)
pred_val_rf = rf.predict(X_val)
pred_test_rf = rf.predict(X_test)

# 4. Gradient Boosting
gb = GradientBoostingRegressor(n_estimators=120, learning_rate=0.05, max_depth=4, subsample=0.85, random_state=42)
gb.fit(X_train, y_train)
pred_val_gb = gb.predict(X_val)
pred_test_gb = gb.predict(X_test)

print("=== VALIDATION SET COMPARISON (LEAKAGE REMOVED) ===")
print("Persistence Val (All):", calculate_metrics(y_val.values, pred_val_pers))
print("Ridge Val (All):", calculate_metrics(y_val.values, pred_val_ridge))
print("Random Forest Val (All):", calculate_metrics(y_val.values, pred_val_rf))
print("Gradient Boosting Val (All):", calculate_metrics(y_val.values, pred_val_gb))

print("\n=== HOLDOUT TEST SET EVALUATION (LEAKAGE REMOVED) ===")
print("Persistence Test (All):", calculate_metrics(y_test.values, pred_test_pers))
print("Ridge Test (All):", calculate_metrics(y_test.values, pred_test_ridge))
print("Random Forest Test (All):", calculate_metrics(y_test.values, pred_test_rf))
print("Gradient Boosting Test (All):", calculate_metrics(y_test.values, pred_test_gb))

print("\n=== HOLDOUT TEST: SUBSEQUENT TRIALS ONLY (k >= 2) ===")
print("Persistence Test (Subsequent):", calculate_metrics(y_test[~test_first].values, pred_test_pers[~test_first]))
print("Ridge Test (Subsequent):", calculate_metrics(y_test[~test_first].values, pred_test_ridge[~test_first]))
print("Random Forest Test (Subsequent):", calculate_metrics(y_test[~test_first].values, pred_test_rf[~test_first]))
print("Gradient Boosting Test (Subsequent):", calculate_metrics(y_test[~test_first].values, pred_test_gb[~test_first]))

print("\n=== HOLDOUT TEST: FIRST TRIALS ONLY (k = 1, DEMOGRAPHIC COHORT PREDICTION) ===")
print("Persistence (Cohort) Test (First):", calculate_metrics(y_test[test_first].values, pred_test_pers[test_first]))
print("Ridge Test (First):", calculate_metrics(y_test[test_first].values, pred_test_ridge[test_first]))
print("Gradient Boosting Test (First):", calculate_metrics(y_test[test_first].values, pred_test_gb[test_first]))
