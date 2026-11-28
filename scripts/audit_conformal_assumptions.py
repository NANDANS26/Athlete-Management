import pandas as pd
import numpy as np
import joblib
import json

pkg = joblib.load('backend/ml/artifacts/champion_model_v1.joblib')
model = pkg['model']
fp = pkg['feature_pipeline']
calib = pkg['conformal_calibration']

df = pd.read_csv('backend/ml/data/processed/validated_longitudinal_dataset.csv')
unique_athletes = df['athlete_uuid'].unique()
rng = np.random.RandomState(42)
shuffled = rng.permutation(unique_athletes)
n_total = len(unique_athletes)
n_train = int(n_total * 0.70)
n_val = int(n_total * 0.15)

train_aths = set(shuffled[:n_train])
val_aths = set(shuffled[n_train:n_train+n_val])
test_aths = set(shuffled[n_train+n_val:])

df_val = df[df['athlete_uuid'].isin(val_aths)].copy().reset_index(drop=True)
df_test = df[df['athlete_uuid'].isin(test_aths)].copy().reset_index(drop=True)

df_feat_val = fp.transform_records(df_val)
X_val, y_val = fp.prepare_xy(df_feat_val, is_training=False)

df_feat_test = fp.transform_records(df_test)
X_test, y_test = fp.prepare_xy(df_feat_test, is_training=False)

pred_tree_val = model.predict(X_val)
pred_dual_val = np.where(df_feat_val['trial_sequence'] == 1, pred_tree_val, df_feat_val['prior_metric_value'])
res_dual_val = np.abs(y_val.values - pred_dual_val)
df_val['res_dual'] = res_dual_val

pred_tree_test = model.predict(X_test)
pred_dual_test = np.where(df_feat_test['trial_sequence'] == 1, pred_tree_test, df_feat_test['prior_metric_value'])
res_dual_test = np.abs(y_test.values - pred_dual_test)
df_test['res_dual'] = res_dual_test

alpha = 0.10

print("=== OBJECTIVE A: COLD START (k=1) ===")
val_k1 = df_val[df_val['trial_sequence'] == 1]
test_k1 = df_test[df_test['trial_sequence'] == 1]
n_val_k1 = len(val_k1)
n_test_k1 = len(test_k1)
p_k1 = min(1.0, np.ceil((n_val_k1 + 1) * (1 - alpha)) / n_val_k1)
q_k1 = float(np.quantile(val_k1['res_dual'], p_k1))
cov_k1 = np.sum(test_k1['res_dual'] <= q_k1)
print(f"Val k=1: n={n_val_k1}, p={p_k1:.4f}, q_k1={q_k1:.6f}s")
print(f"Test k=1 coverage: {cov_k1}/{n_test_k1} = {cov_k1/n_test_k1*100:.2f}%")

print("\n=== OBJECTIVE B: REPEAT TRIALS (k>=2) ===")
# 1. Row-level split conformal
val_ksub = df_val[df_val['trial_sequence'] > 1]
test_ksub = df_test[df_test['trial_sequence'] > 1]
n_val_ksub = len(val_ksub)
n_test_ksub = len(test_ksub)
p_ksub_row = min(1.0, np.ceil((n_val_ksub + 1) * (1 - alpha)) / n_val_ksub)
q_ksub_row = float(np.quantile(val_ksub['res_dual'], p_ksub_row))
cov_ksub_row = np.sum(test_ksub['res_dual'] <= q_ksub_row)
print(f"Row-level: n={n_val_ksub}, p={p_ksub_row:.4f}, q={q_ksub_row:.6f}s")
print(f"Test row coverage: {cov_ksub_row}/{n_test_ksub} = {cov_ksub_row/n_test_ksub*100:.2f}%")

# 2. Athlete-level maximum residual calibration on repeat trials
ath_repeat_max_val = val_ksub.groupby('athlete_uuid')['res_dual'].max()
n_ath_repeat = len(ath_repeat_max_val)
p_ath_repeat = min(1.0, np.ceil((n_ath_repeat + 1) * (1 - alpha)) / n_ath_repeat)
q_ath_repeat = float(np.quantile(ath_repeat_max_val, p_ath_repeat))
# Check coverage on test: athlete-level and row-level
cov_ksub_ath_row = np.sum(test_ksub['res_dual'] <= q_ath_repeat)
test_repeat_max = test_ksub.groupby('athlete_uuid')['res_dual'].max()
cov_ksub_ath_ath = np.sum(test_repeat_max <= q_ath_repeat)
print(f"Athlete-level max repeat: n_aths={n_ath_repeat}, p={p_ath_repeat:.4f}, q={q_ath_repeat:.6f}s")
print(f"Test row coverage using athlete-level q: {cov_ksub_ath_row}/{n_test_ksub} = {cov_ksub_ath_row/n_test_ksub*100:.2f}%")
print(f"Test athlete-level simultaneous repeat coverage: {cov_ksub_ath_ath}/{len(test_repeat_max)} = {cov_ksub_ath_ath/len(test_repeat_max)*100:.2f}%")

print("\n=== OBJECTIVE C: SIMULTANEOUS TRAJECTORY (All Trials) ===")
ath_max_val = df_val.groupby('athlete_uuid')['res_dual'].max()
n_aths_val = len(ath_max_val)
p_traj = min(1.0, np.ceil((n_aths_val + 1) * (1 - alpha)) / n_aths_val)
q_traj = float(np.quantile(ath_max_val, p_traj))
ath_max_test = df_test.groupby('athlete_uuid')['res_dual'].max()
n_aths_test = len(ath_max_test)
cov_traj = np.sum(ath_max_test <= q_traj)
print(f"Val aths={n_aths_val}, p={p_traj:.4f}, q_traj={q_traj:.6f}s")
print(f"Test trajectory coverage: {cov_traj}/{n_aths_test} = {cov_traj/n_aths_test*100:.2f}%")

print("\n=== RESIDUAL SUMMARY STATISTICS ===")
print("Val k=1 residuals: min={:.4f}, p50={:.4f}, p90={:.4f}, max={:.4f}".format(
    val_k1['res_dual'].min(), val_k1['res_dual'].median(), np.percentile(val_k1['res_dual'], 90), val_k1['res_dual'].max()
))
print("Val k>=2 residuals: min={:.4f}, p50={:.4f}, p90={:.4f}, max={:.4f}".format(
    val_ksub['res_dual'].min(), val_ksub['res_dual'].median(), np.percentile(val_ksub['res_dual'], 90), val_ksub['res_dual'].max()
))
print("Test k=1 residuals: min={:.4f}, p50={:.4f}, p90={:.4f}, max={:.4f}".format(
    test_k1['res_dual'].min(), test_k1['res_dual'].median(), np.percentile(test_k1['res_dual'], 90), test_k1['res_dual'].max()
))
print("Test k>=2 residuals: min={:.4f}, p50={:.4f}, p90={:.4f}, max={:.4f}".format(
    test_ksub['res_dual'].min(), test_ksub['res_dual'].median(), np.percentile(test_ksub['res_dual'], 90), test_ksub['res_dual'].max()
))
