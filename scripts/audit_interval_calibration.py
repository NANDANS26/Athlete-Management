"""
Audit script evaluating empirical prediction interval coverage and conformal calibration.
"""

import sys
sys.path.insert(0, ".")
import pandas as pd
import numpy as np

from scripts.audit_clean_evaluation import (
    clean_val, clean_test,
    X_val, y_val, X_test, y_test,
    pred_val_gb, pred_test_gb
)

# 1. Existing implementation: +/- 1.645 * residual_std (fitted on test set residual_std = 0.0173)
resid_std_old = 0.0173
margin_old = 1.645 * resid_std_old
low_old = pred_test_gb - margin_old
high_old = pred_test_gb + margin_old
covered_old = (y_test.values >= low_old) & (y_test.values <= high_old)
cov_rate_old = np.mean(covered_old) * 100.0

print(f"--- EXISTING INTERVAL METHOD (+/- 1.645 * 0.0173 = {margin_old:.4f}s) ---")
print(f"Reported Confidence: 90.0%")
print(f"Actual Empirical Test Coverage: {cov_rate_old:.2f}% (Width: {2*margin_old:.4f}s)")

# 2. Conformal Prediction calibrated on VALIDATION set (clean split conformal)
val_residuals = np.abs(y_val.values - pred_val_gb)
alpha = 0.10 # 90% target coverage
n_val = len(val_residuals)
# Conformal quantile: ceil((n_val + 1) * (1 - alpha)) / n_val
q_level = np.ceil((n_val + 1) * (1 - alpha)) / n_val
q_conf = np.quantile(val_residuals, q_level)

low_conf = pred_test_gb - q_conf
high_conf = pred_test_gb + q_conf
covered_conf = (y_test.values >= low_conf) & (y_test.values <= high_conf)
cov_rate_conf = np.mean(covered_conf) * 100.0

print(f"\n--- SPLIT CONFORMAL PREDICTION (Calibrated on Validation Set, n={n_val}) ---")
print(f"Target Coverage: 90.0%")
print(f"Conformal Calibration Margin: +/- {q_conf:.4f}s (Interval Width: {2*q_conf:.4f}s)")
print(f"Actual Empirical Holdout Test Coverage: {cov_rate_conf:.2f}%")

# Coverage by sport
df_test_eval = clean_test.copy()
df_test_eval["covered_old"] = covered_old
df_test_eval["covered_conf"] = covered_conf
df_test_eval["residual"] = np.abs(y_test.values - pred_test_gb)

print("\n--- COVERAGE BY SPORT ---")
for sport, grp in df_test_eval.groupby("sport"):
    c_old = grp["covered_old"].mean() * 100.0
    c_conf = grp["covered_conf"].mean() * 100.0
    mean_res = grp["residual"].mean()
    print(f"Sport: {sport:15s} (n={len(grp):2d}) | Existing Cov: {c_old:5.1f}% | Conformal Cov: {c_conf:5.1f}% | Mean Abs Res: {mean_res:.4f}s")
