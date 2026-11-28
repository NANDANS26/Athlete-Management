import pandas as pd
import numpy as np
from backend.ml.features.pipeline import FeaturePipeline
from sklearn.ensemble import GradientBoostingRegressor

df = pd.read_csv('backend/ml/data/processed/validated_longitudinal_dataset.csv')
unique_athletes = df['athlete_uuid'].unique()
rng = np.random.RandomState(42)
shuffled = rng.permutation(unique_athletes)

aths_train = set(shuffled[:175])
aths_val = set(shuffled[175:212])
aths_test = set(shuffled[212:])

df_train = df[df['athlete_uuid'].isin(aths_train)].copy()
df_val = df[df['athlete_uuid'].isin(aths_val)].copy()
df_test = df[df['athlete_uuid'].isin(aths_test)].copy()

fp = FeaturePipeline(random_seed=42)
fp.fit_cohort_baselines(df_train)

X_train, y_train = fp.prepare_xy(fp.transform_records(df_train), is_training=True)
X_val, y_val = fp.prepare_xy(fp.transform_records(df_val), is_training=False)
X_test, y_test = fp.prepare_xy(fp.transform_records(df_test), is_training=False)

gb = GradientBoostingRegressor(n_estimators=120, learning_rate=0.05, max_depth=4, subsample=0.85, random_state=42)
gb.fit(X_train, y_train)

# Evaluate on Validation set to get calibration margins:
df_val['pred_tree'] = gb.predict(X_val)
df_val['pred_dual'] = np.where(df_val['trial_sequence'] == 1, df_val['pred_tree'], df_val['prior_metric_value'])
df_val['res_dual'] = np.abs(y_val.values - df_val['pred_dual'])

alpha = 0.10
res_k1 = df_val[df_val['trial_sequence'] == 1]['res_dual'].values
n_k1 = len(res_k1)
q_k1 = float(np.quantile(res_k1, min(1.0, np.ceil((n_k1 + 1) * 0.90) / n_k1)))

res_ksub = df_val[df_val['trial_sequence'] > 1]['res_dual'].values
n_ksub = len(res_ksub)
q_ksub = float(np.quantile(res_ksub, min(1.0, np.ceil((n_ksub + 1) * 0.90) / n_ksub)))

ath_max_val = df_val.groupby('athlete_uuid')['res_dual'].max().values
n_ath = len(ath_max_val)
q_traj = float(np.quantile(ath_max_val, min(1.0, np.ceil((n_ath + 1) * 0.90) / n_ath)))

print(f"Calibrated Margins (Val rows={len(df_val)}, aths={n_ath}):")
print(f"  Objective A: k=1 Cold-Start Tree Margin: +/- {q_k1:.4f}s (n={n_k1})")
print(f"  Objective B: k>=2 Repeat Persistence Margin: +/- {q_ksub:.4f}s (n={n_ksub})")
print(f"  Objective C: Simultaneous Trajectory Margin: +/- {q_traj:.4f}s (n_aths={n_ath})")

# Evaluate on Holdout Test Set:
df_test['pred_tree'] = gb.predict(X_test)
df_test['pred_dual'] = np.where(df_test['trial_sequence'] == 1, df_test['pred_tree'], df_test['prior_metric_value'])
df_test['res_dual'] = np.abs(y_test.values - df_test['pred_dual'])

test_k1 = df_test[df_test['trial_sequence'] == 1]
test_ksub = df_test[df_test['trial_sequence'] > 1]

cov_k1 = np.mean(test_k1['res_dual'] <= q_k1)
cov_ksub = np.mean(test_ksub['res_dual'] <= q_ksub)
c_k1 = int(np.sum(test_k1['res_dual'] <= q_k1))
c_ksub = int(np.sum(test_ksub['res_dual'] <= q_ksub))

strat_covered = np.where(df_test['trial_sequence'] == 1, df_test['res_dual'] <= q_k1, df_test['res_dual'] <= q_ksub)
cov_strat_overall = np.mean(strat_covered)
c_strat = int(np.sum(strat_covered))

ath_max_test = df_test.groupby('athlete_uuid')['res_dual'].max().values
cov_traj = np.mean(ath_max_test <= q_traj)
c_traj = int(np.sum(ath_max_test <= q_traj))

print(f"\nHoldout Test Set Coverage Results (Total rows: {len(df_test)}, Total aths: {df_test['athlete_uuid'].nunique()}):")
print(f"  Objective A (k=1) Coverage: {cov_k1*100:.2f}% ({c_k1}/{len(test_k1)}) [Target >= 90%]")
print(f"  Objective B (k>=2) Coverage: {cov_ksub*100:.2f}% ({c_ksub}/{len(test_ksub)}) [Target >= 90%]")
print(f"  Stratified Overall Coverage: {cov_strat_overall*100:.2f}% ({c_strat}/{len(df_test)})")
print(f"  Objective C (Simultaneous Trajectory) Coverage: {cov_traj*100:.2f}% ({c_traj}/{len(ath_max_test)}) [Target >= 90%]")
