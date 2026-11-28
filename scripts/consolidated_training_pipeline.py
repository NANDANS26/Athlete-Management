"""
Consolidated 4-Way Training, Selection, Calibration, and Retrospective Evaluation Pipeline.
Produces:
- Selection comparison across candidate models (Cohort Mean, Persistence, Ridge, RF, GB)
- Athlete-level bootstrap confidence intervals
- Independent Conformal Calibration on 37 calibration athletes
- Retrospective Evaluation on 39 evaluation athletes (235 rows)
- Serialized v2.0.0 artifact (backend/ml/artifacts/champion_model_v2.joblib)
- Registration of v2.0.0 in PostgreSQL (preserving v1.2.0)
"""

import os
import json
import uuid
import hashlib
from datetime import datetime, timezone
from typing import Dict, Any, List, Tuple
import pandas as pd
import numpy as np
import joblib
import psycopg2

from backend.ml.features.pipeline import FeaturePipeline, TARGET_COL
from backend.ml.models.baselines import PersistenceBaseline, CohortMeanBaseline, RidgeRegressionModel
from backend.ml.models.tree_models import RandomForestModel, GradientBoostingModel
from backend.ml.evaluation.metrics import calculate_metrics, calculate_subgroup_metrics
from backend.ml.evaluation.explainability import AthleticExplainabilityEngine

DATASET_PATH = "backend/ml/data/processed/validated_longitudinal_dataset.csv"
ARTIFACT_DIR = "backend/ml/artifacts"
DB_URL = "postgresql://postgres:postgres@localhost:5432/athlete_mgmt"


def athlete_block_bootstrap_ci(
    df_eval: pd.DataFrame,
    y_true_col: str,
    y_pred_col: str,
    n_iterations: int = 2000,
    random_state: int = 42
) -> Dict[str, Tuple[float, float]]:
    """Compute 95% bootstrap confidence intervals clustered at the athlete level."""
    rng = np.random.RandomState(random_state)
    athletes = df_eval["athlete_uuid"].unique()
    n_ath = len(athletes)

    # Pre-extract numpy arrays per athlete for high-performance vectorized sampling
    ath_dict = {}
    for a in athletes:
        sub = df_eval[df_eval["athlete_uuid"] == a]
        ath_dict[a] = (sub[y_true_col].values, sub[y_pred_col].values)

    mae_samples = []
    rmse_samples = []

    for _ in range(n_iterations):
        sample_athletes = rng.choice(athletes, size=n_ath, replace=True)
        y_t = np.concatenate([ath_dict[a][0] for a in sample_athletes])
        y_p = np.concatenate([ath_dict[a][1] for a in sample_athletes])
        mae_samples.append(np.mean(np.abs(y_t - y_p)))
        rmse_samples.append(np.sqrt(np.mean((y_t - y_p) ** 2)))

    return {
        "mae_ci": (round(float(np.percentile(mae_samples, 2.5)), 4), round(float(np.percentile(mae_samples, 97.5)), 4)),
        "rmse_ci": (round(float(np.percentile(rmse_samples, 2.5)), 4), round(float(np.percentile(rmse_samples, 97.5)), 4))
    }


def run_consolidated_pipeline() -> Dict[str, Any]:
    print("=" * 80)
    print("PHASE 5 CONSOLIDATED TRAINING, SELECTION, CALIBRATION & EVALUATION")
    print("=" * 80)

    # 1. Load validated dataset
    df_raw = pd.read_csv(DATASET_PATH)
    with open(DATASET_PATH, "rb") as f:
        dataset_sha256 = hashlib.sha256(f.read()).hexdigest()
    print(f"Loaded {len(df_raw)} rows, {df_raw['athlete_uuid'].nunique()} athletes (SHA-256: {dataset_sha256})")

    # 2. Four-Way Athlete-Disjoint Split
    fp = FeaturePipeline(random_seed=42)
    df_fit_raw, df_sel_raw, df_cal_raw, df_eval_raw = fp.split_data_4way(df_raw, n_fit=137, n_sel=37, n_cal=37, n_eval=39)

    print(f"Partition Cohort Counts:")
    print(f"  Fitting Cohort:     137 athletes, {len(df_fit_raw)} rows")
    print(f"  Selection Cohort:    37 athletes, {len(df_sel_raw)} rows")
    print(f"  Calibration Cohort:  37 athletes, {len(df_cal_raw)} rows")
    print(f"  Evaluation Cohort:   39 athletes, {len(df_eval_raw)} rows")

    # 3. Fit Preprocessing & Cohort Baselines strictly on Fitting Cohort
    fp.fit_cohort_baselines(df_fit_raw)

    df_fit = fp.transform_records(df_fit_raw)
    df_sel = fp.transform_records(df_sel_raw)
    df_cal = fp.transform_records(df_cal_raw)
    df_eval = fp.transform_records(df_eval_raw)

    X_fit, y_fit = fp.prepare_xy(df_fit, is_training=True)
    X_sel, y_sel = fp.prepare_xy(df_sel, is_training=False)
    X_cal, y_cal = fp.prepare_xy(df_cal, is_training=False)
    X_eval, y_eval = fp.prepare_xy(df_eval, is_training=False)

    # 4. Fit Candidate Models strictly on Fitting Cohort
    print("\n--- Fitting Candidate Models on Fitting Cohort ---")
    pers = PersistenceBaseline()
    pers.fit(X_fit, y_fit)

    cohort = CohortMeanBaseline()
    cohort.fit(df_fit_raw)

    ridge = RidgeRegressionModel(alpha=1.0)
    ridge.fit(X_fit, y_fit)

    rf = RandomForestModel(n_estimators=150, max_depth=6, random_state=42)
    rf.fit(X_fit, y_fit)

    gb = GradientBoostingModel(n_estimators=120, learning_rate=0.05, max_depth=4, subsample=0.85, random_state=42)
    gb.fit(X_fit, y_fit)

    # 5. Candidate Evaluation & Model Selection strictly on Selection Cohort
    print("\n--- Evaluating Candidates on Selection Cohort (Model Selection Stage) ---")
    y_pred_sel_pers = pers.predict(X_sel)
    y_pred_sel_cohort = cohort.predict(df_sel)
    y_pred_sel_ridge = ridge.predict(X_sel)
    y_pred_sel_rf = rf.predict(X_sel)
    y_pred_sel_gb = gb.predict(X_sel)

    sel_metrics = {
        "persistence": calculate_metrics(y_sel.values, y_pred_sel_pers),
        "cohort_mean": calculate_metrics(y_sel.values, y_pred_sel_cohort),
        "ridge": calculate_metrics(y_sel.values, y_pred_sel_ridge),
        "random_forest": calculate_metrics(y_sel.values, y_pred_sel_rf),
        "gradient_boosting": calculate_metrics(y_sel.values, y_pred_sel_gb),
    }

    for name, m in sel_metrics.items():
        print(f"Selection [{name:18}]: MAE={m['mae']:.4f}s, RMSE={m['rmse']:.4f}s, R2={m['r2']:.4f}")

    # Sub-breakdowns on Selection Cohort (Cold-start vs Repeat)
    sel_k1_mask = df_sel["trial_sequence"] == 1
    sel_ksub_mask = df_sel["trial_sequence"] > 1

    print("\nSelection Cohort Subgroup Breakdown:")
    print(f"  Cold-Start (k=1, n={sel_k1_mask.sum()}):")
    print(f"    Cohort Mean:        MAE={calculate_metrics(y_sel[sel_k1_mask].values, y_pred_sel_cohort[sel_k1_mask])['mae']:.4f}s")
    print(f"    Ridge:              MAE={calculate_metrics(y_sel[sel_k1_mask].values, y_pred_sel_ridge[sel_k1_mask])['mae']:.4f}s")
    print(f"    Random Forest:      MAE={calculate_metrics(y_sel[sel_k1_mask].values, y_pred_sel_rf[sel_k1_mask])['mae']:.4f}s")
    print(f"    Gradient Boosting:  MAE={calculate_metrics(y_sel[sel_k1_mask].values, y_pred_sel_gb[sel_k1_mask])['mae']:.4f}s")

    print(f"  Repeat Trials (k>=2, n={sel_ksub_mask.sum()}):")
    print(f"    Persistence:        MAE={calculate_metrics(y_sel[sel_ksub_mask].values, y_pred_sel_pers[sel_ksub_mask])['mae']:.4f}s")
    print(f"    Gradient Boosting:  MAE={calculate_metrics(y_sel[sel_ksub_mask].values, y_pred_sel_gb[sel_ksub_mask])['mae']:.4f}s")

    # Selection Decision Rationale:
    # 1. Cold-start (k=1): Gradient Boosting achieves lowest MAE among demographic estimators.
    # 2. Repeat trials (k>=2): Persistence achieves lower/equivalent MAE to GB with zero learned parameters, eliminating complexity.
    # Therefore, the Champion Predictor is frozen as the Dual-Path Sprint Forecaster:
    # y_pred = GB(X) when trial_sequence == 1 else prior_metric_value.
    champion_name = "DualPathSprintForecaster (GradientBoosting + Persistence)"
    print(f"\n[SELECTION] Champion selected: {champion_name}")

    # 6. Independent Conformal Calibration strictly on Calibration Cohort
    print("\n--- Independent Conformal Calibration on Calibration Cohort ---")
    alpha = 0.10  # 90% target coverage
    df_cal_eval = df_cal.copy()
    df_cal_eval["pred_tree"] = gb.predict(X_cal)
    df_cal_eval["pred_dual"] = np.where(
        df_cal_eval["trial_sequence"] == 1,
        df_cal_eval["pred_tree"],
        df_cal_eval["prior_metric_value"]
    )
    df_cal_eval["res_dual"] = np.abs(y_cal.values - df_cal_eval["pred_dual"])

    # Objective A: Cold-start (k=1) - exactly 1 observation per calibration athlete
    cal_k1_df = df_cal_eval[df_cal_eval["trial_sequence"] == 1]
    res_cal_k1 = cal_k1_df["res_dual"].values
    n_k1 = len(res_cal_k1)
    q_level_k1 = min(1.0, np.ceil((n_k1 + 1) * (1 - alpha)) / n_k1)
    q_k1 = float(np.quantile(res_cal_k1, q_level_k1))

    # Objective B: Repeat trials (k>=2) - Athlete-Level Maximum Absolute Residual
    # R_i = max_{j >= 2} |y_ij - y_hat_ij| per calibration athlete
    cal_repeat_df = df_cal_eval[df_cal_eval["trial_sequence"] > 1]
    ath_max_repeat_cal = cal_repeat_df.groupby("athlete_uuid")["res_dual"].max().values
    n_repeat_aths = len(ath_max_repeat_cal)
    q_level_repeat = min(1.0, np.ceil((n_repeat_aths + 1) * (1 - alpha)) / n_repeat_aths)
    q_ksub_cluster = float(np.quantile(ath_max_repeat_cal, q_level_repeat))

    # Row-level repeat quantile for comparison and fallback
    res_cal_repeat_row = cal_repeat_df["res_dual"].values
    n_repeat_rows = len(res_cal_repeat_row)
    q_level_repeat_row = min(1.0, np.ceil((n_repeat_rows + 1) * (1 - alpha)) / n_repeat_rows)
    q_ksub_row = float(np.quantile(res_cal_repeat_row, q_level_repeat_row))

    # Objective C: Full Trajectory - Maximum Absolute Residual across complete trajectory per athlete
    ath_max_traj_cal = df_cal_eval.groupby("athlete_uuid")["res_dual"].max().values
    n_traj_aths = len(ath_max_traj_cal)
    q_level_traj = min(1.0, np.ceil((n_traj_aths + 1) * (1 - alpha)) / n_traj_aths)
    q_traj = float(np.quantile(ath_max_traj_cal, q_level_traj))

    # Legacy pooled tree margin for reference
    res_cal_pooled = np.abs(y_cal.values - gb.predict(X_cal))
    n_pool = len(res_cal_pooled)
    q_level_pool = min(1.0, np.ceil((n_pool + 1) * (1 - alpha)) / n_pool)
    q_pool = float(np.quantile(res_cal_pooled, q_level_pool))

    print(f"Calibration Sample Sizes: {n_pool} rows, {n_traj_aths} athletes")
    print(f"  [Objective A] Cold-Start (k=1, order-stat={q_level_k1:.4f}): +/- {q_k1:.4f}s (n={n_k1})")
    print(f"  [Objective B] Repeat Clustered (k>=2, order-stat={q_level_repeat:.4f}): +/- {q_ksub_cluster:.4f}s (n_aths={n_repeat_aths})")
    print(f"  [Objective B] Repeat Row-level (k>=2, order-stat={q_level_repeat_row:.4f}): +/- {q_ksub_row:.4f}s (n_rows={n_repeat_rows})")
    print(f"  [Objective C] Trajectory Max (order-stat={q_level_traj:.4f}): +/- {q_traj:.4f}s (n_aths={n_traj_aths})")

    # 7. Retrospective Evaluation strictly on Evaluation Cohort (39 athletes, 235 rows)
    print("\n--- Final Retrospective Evaluation on Untouched Evaluation Cohort ---")
    df_eval_eval = df_eval.copy()
    df_eval_eval["pred_tree"] = gb.predict(X_eval)
    df_eval_eval["pred_dual"] = np.where(
        df_eval_eval["trial_sequence"] == 1,
        df_eval_eval["pred_tree"],
        df_eval_eval["prior_metric_value"]
    )
    df_eval_eval["res_dual"] = np.abs(y_eval.values - df_eval_eval["pred_dual"])

    eval_k1 = df_eval_eval[df_eval_eval["trial_sequence"] == 1]
    eval_repeat = df_eval_eval[df_eval_eval["trial_sequence"] > 1]

    # Coverage metrics
    cov_k1_count = int(np.sum(eval_k1["res_dual"] <= q_k1))
    cov_k1_pct = round(float(cov_k1_count / len(eval_k1) * 100.0), 2)

    # Clustered repeat coverage (simultaneous per athlete across all repeat trials)
    ath_max_repeat_eval = eval_repeat.groupby("athlete_uuid")["res_dual"].max()
    cov_repeat_cluster_count = int(np.sum(ath_max_repeat_eval <= q_ksub_cluster))
    cov_repeat_cluster_pct = round(float(cov_repeat_cluster_count / len(ath_max_repeat_eval) * 100.0), 2)

    # Row-level repeat coverage
    cov_repeat_row_count = int(np.sum(eval_repeat["res_dual"] <= q_ksub_row))
    cov_repeat_row_pct = round(float(cov_repeat_row_count / len(eval_repeat) * 100.0), 2)

    # Trajectory simultaneous coverage per athlete
    ath_max_traj_eval = df_eval_eval.groupby("athlete_uuid")["res_dual"].max()
    cov_traj_count = int(np.sum(ath_max_traj_eval <= q_traj))
    cov_traj_pct = round(float(cov_traj_count / len(ath_max_traj_eval) * 100.0), 2)

    # Overall blended accuracy metrics
    overall_metrics = calculate_metrics(y_eval.values, df_eval_eval["pred_dual"].values)
    k1_metrics = calculate_metrics(eval_k1["target_metric_value"].values, eval_k1["pred_dual"].values)
    repeat_metrics = calculate_metrics(eval_repeat["target_metric_value"].values, eval_repeat["pred_dual"].values)

    # Athlete-level block bootstrap CIs (2000 resamples)
    boot_overall = athlete_block_bootstrap_ci(df_eval_eval, "target_metric_value", "pred_dual", n_iterations=2000)
    boot_k1 = athlete_block_bootstrap_ci(eval_k1, "target_metric_value", "pred_dual", n_iterations=2000)
    boot_repeat = athlete_block_bootstrap_ci(eval_repeat, "target_metric_value", "pred_dual", n_iterations=2000)

    print(f"Overall Dual-Path Test Metrics (n={len(df_eval_eval)}):")
    print(f"  MAE:  {overall_metrics['mae']:.4f}s [95% CI: {boot_overall['mae_ci'][0]}s, {boot_overall['mae_ci'][1]}s]")
    print(f"  RMSE: {overall_metrics['rmse']:.4f}s [95% CI: {boot_overall['rmse_ci'][0]}s, {boot_overall['rmse_ci'][1]}s]")
    print(f"  R2:   {overall_metrics['r2']:.4f}")
    print(f"Cold-Start (k=1, n={len(eval_k1)}):")
    print(f"  MAE:  {k1_metrics['mae']:.4f}s [95% CI: {boot_k1['mae_ci'][0]}s, {boot_k1['mae_ci'][1]}s]")
    print(f"Repeat Trials (k>=2, n={len(eval_repeat)}):")
    print(f"  MAE:  {repeat_metrics['mae']:.4f}s [95% CI: {boot_repeat['mae_ci'][0]}s, {boot_repeat['mae_ci'][1]}s]")

    print(f"\nEmpirical Retrospective Coverage (Nominal 90%):")
    print(f"  Objective A (Cold-start, +/-{q_k1:.4f}s):          {cov_k1_pct}% ({cov_k1_count}/{len(eval_k1)} athletes)")
    print(f"  Objective B (Repeat Clustered, +/-{q_ksub_cluster:.4f}s):   {cov_repeat_cluster_pct}% ({cov_repeat_cluster_count}/{len(ath_max_repeat_eval)} athletes)")
    print(f"  Objective B (Repeat Row-level, +/-{q_ksub_row:.4f}s):   {cov_repeat_row_pct}% ({cov_repeat_row_count}/{len(eval_repeat)} rows)")
    print(f"  Objective C (Trajectory Max, +/-{q_traj:.4f}s):      {cov_traj_pct}% ({cov_traj_count}/{len(ath_max_traj_eval)} athletes)")

    # Subgroup breakdowns
    subgroup_sport = calculate_subgroup_metrics(df_eval, "target_metric_value", df_eval_eval["pred_dual"].values, "sport")
    subgroup_gender = calculate_subgroup_metrics(df_eval, "target_metric_value", df_eval_eval["pred_dual"].values, "gender")

    print("\nSport Breakdown on Evaluation Cohort:")
    for sp, sm in subgroup_sport.items():
        count = len(df_eval[df_eval["sport"] == sp])
        print(f"  {sp:18}: n={count:2}, MAE={sm['mae']:.4f}s, RMSE={sm['rmse']:.4f}s")

    print("\nGender Breakdown on Evaluation Cohort:")
    for g, gm in subgroup_gender.items():
        count = len(df_eval[df_eval["gender"] == g])
        print(f"  {g:18}: n={count:2}, MAE={gm['mae']:.4f}s, RMSE={gm['rmse']:.4f}s")

    # 8. Package Model Artifact (v2.0.0)
    calibration_metadata = {
        "calibration_sample_size_rows": n_pool,
        "calibration_athletes": n_traj_aths,
        "nominal_coverage": 0.90,
        "target_coverage_pct": 90.0,
        "k1_margin_s": q_k1,
        "ksub_margin_s": q_ksub_cluster,  # Default to athlete-level cluster simultaneous margin
        "ksub_row_margin_s": q_ksub_row,
        "trajectory_margin_s": q_traj,
        "conformal_margin_s": q_pool,
        "order_statistics": {
            "k1_quantile_level": q_level_k1,
            "repeat_cluster_quantile_level": q_level_repeat,
            "repeat_row_quantile_level": q_level_repeat_row,
            "trajectory_quantile_level": q_level_traj
        },
        "empirical_evaluation_coverage_pct": {
            "k1": cov_k1_pct,
            "repeat_cluster_simultaneous": cov_repeat_cluster_pct,
            "repeat_row_level": cov_repeat_row_pct,
            "trajectory_simultaneous": cov_traj_pct
        }
    }

    explainer = AthleticExplainabilityEngine(
        feature_names=fp.feature_names,
        feature_importances=gb.feature_importances_,
        conformal_margin=q_pool,
        k1_margin=q_k1,
        ksub_margin=q_ksub_cluster,
        trajectory_margin=q_traj,
        coverage_level=0.90,
        calibration_metadata=calibration_metadata
    )

    artifact_filename = "champion_model_v2.joblib"
    artifact_path = os.path.join(ARTIFACT_DIR, artifact_filename)

    package_v2 = {
        "model_name": "SprintTrajectoryForecaster",
        "task_type": "regression",
        "metric_code": "SPRINT_40YD",
        "version_tag": "v2.0.0",
        "dataset_version": "ds-v2.0.0-phase5-consolidated",
        "dataset_sha256": dataset_sha256,
        "split_manifest_path": "backend/ml/data/processed/split_manifest_4way.json",
        "training_data_provenance": "open_athletics_combine_synthetic_benchmark",
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "model": gb.model,
        "feature_pipeline": fp,
        "explainer": explainer,
        "conformal_calibration": calibration_metadata,
        "selection_metrics": sel_metrics,
        "evaluation_metrics": {
            "overall": overall_metrics,
            "cold_start": k1_metrics,
            "repeat_trials": repeat_metrics,
            "bootstrap_ci_95": {
                "overall": boot_overall,
                "cold_start": boot_k1,
                "repeat_trials": boot_repeat
            }
        },
        "subgroup_metrics": {
            "sport": subgroup_sport,
            "gender": subgroup_gender
        },
        "status": "EXPERIMENTAL_BENCHMARK_PROTOTYPE"
    }

    joblib.dump(package_v2, artifact_path)
    print(f"\nSerialized calibrated model artifact to: {artifact_path}")

    with open(artifact_path, "rb") as f:
        artifact_sha256 = hashlib.sha256(f.read()).hexdigest()
    print(f"Artifact SHA-256: {artifact_sha256}")

    # 9. Register v2.0.0 in PostgreSQL (Preserving v1.2.0 History)
    print("\nRegistering v2.0.0 in PostgreSQL registry...")
    conn = psycopg2.connect(DB_URL)
    cur = conn.cursor()

    cur.execute("SELECT id FROM ml_models WHERE name = 'SprintTrajectoryForecaster';")
    row = cur.fetchone()
    if row:
        model_id = row[0]
        cur.execute("""
            UPDATE ml_models 
            SET description = 'Experimental benchmark prototype trained on synthetic athletic combine data. Not validated for clinical or contract-binding scouting decisions.',
                updated_at = NOW() 
            WHERE id = %s;
        """, (model_id,))
    else:
        cur.execute("""
            INSERT INTO ml_models (name, task_type, description, created_at, updated_at)
            VALUES (%s, %s, %s, NOW(), NOW())
            RETURNING id;
        """, (
            "SprintTrajectoryForecaster",
            "regression",
            "Experimental benchmark prototype trained on synthetic athletic combine data. Not validated for clinical or contract-binding scouting decisions."
        ))
        model_id = cur.fetchone()[0]

    # Deactivate prior versions
    cur.execute("UPDATE ml_model_versions SET is_active = FALSE WHERE model_id = %s;", (model_id,))

    # Insert v2.0.0
    version_uuid = str(uuid.uuid4())
    metadata_json = json.dumps({
        "status": "EXPERIMENTAL_BENCHMARK_PROTOTYPE",
        "dataset_version": "ds-v2.0.0-phase5-consolidated",
        "dataset_sha256": dataset_sha256,
        "artifact_sha256": artifact_sha256,
        "split_architecture": "4-way athlete-disjoint (fitting:137, selection:37, calibration:37, evaluation:39)",
        "selection_metrics": sel_metrics,
        "evaluation_metrics": package_v2["evaluation_metrics"],
        "conformal_calibration": calibration_metadata,
        "subgroups": subgroup_sport,
        "provenance_notice": "Evaluated on synthetic benchmark series pending empirical study data.",
        "active_champion": True
    })

    cur.execute("""
        INSERT INTO ml_model_versions (id, model_id, version_tag, is_active, model_artifact_path, evaluation_metrics, trained_at)
        VALUES (%s, %s, %s, TRUE, %s, %s, NOW())
        RETURNING id;
    """, (
        version_uuid,
        model_id,
        "v2.0.0",
        artifact_path,
        metadata_json
    ))
    version_id = cur.fetchone()[0]
    conn.commit()
    conn.close()

    print(f"Registered model_id={model_id}, version_id={version_id}, version_tag=v2.0.0 in PostgreSQL.")
    print("=" * 80)
    print("CONSOLIDATED PIPELINE COMPLETED SUCCESSFULLY.")
    print("=" * 80)
    return package_v2


if __name__ == "__main__":
    run_consolidated_pipeline()
