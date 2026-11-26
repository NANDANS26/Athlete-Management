import pandas as pd
import numpy as np
import joblib

pkg = joblib.load('backend/ml/artifacts/champion_model_v1.joblib')
model = pkg['model']
fp = pkg['feature_pipeline']

df = pd.read_csv('backend/ml/data/processed/validated_longitudinal_dataset.csv')
unique_athletes = df['athlete_uuid'].unique()
rng = np.random.RandomState(42)
shuffled = rng.permutation(unique_athletes)
n_total = len(unique_athletes)
n_train = int(n_total * 0.70)
n_val = int(n_total * 0.15)
test_aths = list(shuffled[n_train+n_val:])
df_test = df[df['athlete_uuid'].isin(test_aths)].copy().reset_index(drop=True)

df_feat_test = fp.transform_records(df_test)
X_test, y_test = fp.prepare_xy(df_feat_test, is_training=False)

# Candidate predictions
pred_gb = model.predict(X_test)
pred_persist = df_feat_test['prior_metric_value'].values # note: k=1 is cohort mean imputed
pred_dual = np.where(df_feat_test['trial_sequence'] == 1, pred_gb, df_feat_test['prior_metric_value'])

df_eval = df_test.copy()
df_eval['y_true'] = y_test.values
df_eval['pred_gb'] = pred_gb
df_eval['pred_persist'] = pred_persist
df_eval['pred_dual'] = pred_dual

# Athlete-level bootstrap (2,000 iterations)
n_boot = 2000
boot_rng = np.random.RandomState(42)

def run_bootstrap_metrics(subset_df):
    aths = subset_df['athlete_uuid'].unique()
    n_a = len(aths)
    
    boot_mae_gb, boot_mae_persist, boot_mae_dual = [], [], []
    boot_rmse_gb, boot_rmse_persist, boot_rmse_dual = [], [], []
    
    for _ in range(n_boot):
        sample_aths = boot_rng.choice(aths, size=n_a, replace=True)
        # Combine sampled athlete rows
        sample_rows = pd.concat([subset_df[subset_df['athlete_uuid'] == a] for a in sample_aths])
        
        # GB
        res_gb = np.abs(sample_rows['y_true'] - sample_rows['pred_gb'])
        boot_mae_gb.append(res_gb.mean())
        boot_rmse_gb.append(np.sqrt((res_gb**2).mean()))
        
        # Persist
        res_p = np.abs(sample_rows['y_true'] - sample_rows['pred_persist'])
        boot_mae_persist.append(res_p.mean())
        boot_rmse_persist.append(np.sqrt((res_p**2).mean()))
        
        # Dual
        res_d = np.abs(sample_rows['y_true'] - sample_rows['pred_dual'])
        boot_mae_dual.append(res_d.mean())
        boot_rmse_dual.append(np.sqrt((res_d**2).mean()))
        
    return {
        'gb': {
            'mae_mean': np.mean(boot_mae_gb),
            'mae_ci': [np.percentile(boot_mae_gb, 2.5), np.percentile(boot_mae_gb, 97.5)],
            'rmse_mean': np.mean(boot_rmse_gb),
            'rmse_ci': [np.percentile(boot_rmse_gb, 2.5), np.percentile(boot_rmse_gb, 97.5)],
        },
        'persist': {
            'mae_mean': np.mean(boot_mae_persist),
            'mae_ci': [np.percentile(boot_mae_persist, 2.5), np.percentile(boot_mae_persist, 97.5)],
            'rmse_mean': np.mean(boot_rmse_persist),
            'rmse_ci': [np.percentile(boot_rmse_persist, 2.5), np.percentile(boot_rmse_persist, 97.5)],
        },
        'dual': {
            'mae_mean': np.mean(boot_mae_dual),
            'mae_ci': [np.percentile(boot_mae_dual, 2.5), np.percentile(boot_mae_dual, 97.5)],
            'rmse_mean': np.mean(boot_rmse_dual),
            'rmse_ci': [np.percentile(boot_rmse_dual, 2.5), np.percentile(boot_rmse_dual, 97.5)],
        }
    }

print("Computing bootstrap for Entire Holdout Test (n=227, 38 athletes)...")
res_overall = run_bootstrap_metrics(df_eval)

print("Computing bootstrap for Cold Start k=1 (n=38, 38 athletes)...")
res_k1 = run_bootstrap_metrics(df_eval[df_eval['trial_sequence'] == 1])

print("Computing bootstrap for Repeat Trials k>=2 (n=189, 38 athletes)...")
res_ksub = run_bootstrap_metrics(df_eval[df_eval['trial_sequence'] > 1])

print("\n=== BOOTSTRAP RESULTS SUMMARY ===")
print("\n--- 1. OVERALL TEST SET (n=227) ---")
for m in ['gb', 'persist', 'dual']:
    d = res_overall[m]
    print(f"{m.upper():8s} | MAE={d['mae_mean']:.4f}s [95% CI: {d['mae_ci'][0]:.4f}s, {d['mae_ci'][1]:.4f}s] | RMSE={d['rmse_mean']:.4f}s [95% CI: {d['rmse_ci'][0]:.4f}s, {d['rmse_ci'][1]:.4f}s]")

print("\n--- 2. COLD-START k=1 ONLY (n=38) ---")
for m in ['gb', 'persist', 'dual']:
    d = res_k1[m]
    print(f"{m.upper():8s} | MAE={d['mae_mean']:.4f}s [95% CI: {d['mae_ci'][0]:.4f}s, {d['mae_ci'][1]:.4f}s] | RMSE={d['rmse_mean']:.4f}s [95% CI: {d['rmse_ci'][0]:.4f}s, {d['rmse_ci'][1]:.4f}s]")

print("\n--- 3. REPEAT TRIALS k>=2 ONLY (n=189) ---")
for m in ['gb', 'persist', 'dual']:
    d = res_ksub[m]
    print(f"{m.upper():8s} | MAE={d['mae_mean']:.4f}s [95% CI: {d['mae_ci'][0]:.4f}s, {d['mae_ci'][1]:.4f}s] | RMSE={d['rmse_mean']:.4f}s [95% CI: {d['rmse_ci'][0]:.4f}s, {d['rmse_ci'][1]:.4f}s]")
