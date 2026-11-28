"""
Evaluation metrics suite for regression models in sports performance forecasting.
Calculates MAE, RMSE, R², MAPE, error distribution percentiles, and subgroup metrics.
"""

from typing import Dict, Any, List
import numpy as np
import pandas as pd
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


def calculate_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    """Calculate core regression metrics."""
    mae = mean_absolute_error(y_true, y_pred)
    mse = mean_squared_error(y_true, y_pred)
    rmse = np.sqrt(mse)
    r2 = r2_score(y_true, y_pred)
    
    # Avoid divide-by-zero for MAPE
    with np.errstate(divide="ignore", invalid="ignore"):
        mape = np.mean(np.abs((y_true - y_pred) / np.where(y_true == 0, 1e-5, y_true))) * 100.0

    residuals = np.abs(y_true - y_pred)
    p50 = float(np.percentile(residuals, 50))
    p90 = float(np.percentile(residuals, 90))
    p95 = float(np.percentile(residuals, 95))
    max_err = float(np.max(residuals))

    return {
        "mae": round(float(mae), 4),
        "rmse": round(float(rmse), 4),
        "r2": round(float(r2), 4),
        "mape_pct": round(float(mape), 2),
        "p50_error": round(p50, 4),
        "p90_error": round(p90, 4),
        "p95_error": round(p95, 4),
        "max_error": round(max_err, 4),
    }


def calculate_subgroup_metrics(
    df: pd.DataFrame, y_true_col: str, y_pred: np.ndarray, group_col: str
) -> Dict[str, Dict[str, float]]:
    """Compute MAE, RMSE, and R² broken down by a specific subgroup."""
    df_eval = df.copy()
    df_eval["y_pred"] = y_pred
    
    subgroups = {}
    for group_val, grp in df_eval.groupby(group_col):
        y_t = grp[y_true_col].values
        y_p = grp["y_pred"].values
        subgroups[str(group_val)] = calculate_metrics(y_t, y_p)
    return subgroups
