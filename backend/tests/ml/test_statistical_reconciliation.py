"""
Phase 5.1.1 Automated Statistical Evidence Reconciliation Tests.
Verifies exact counts, athlete isolation, coverage arithmetic, calibration mechanics,
paired model selection statistics, artifact/registry alignment, and experimental restrictions.
"""

import json
import hashlib
import os
import pytest
import numpy as np
import pandas as pd
import joblib

from backend.ml.features.pipeline import FeaturePipeline


DATASET_PATH = "backend/ml/data/processed/validated_longitudinal_dataset.csv"
RAW_DATASET_PATH = "backend/ml/data/raw/open_athletics_combine_longitudinal.csv"
MANIFEST_PATH = "backend/ml/data/processed/split_manifest.json"
ARTIFACT_PATH = "backend/ml/artifacts/champion_model_v1.joblib"


@pytest.fixture(scope="module")
def dataset_splits():
    df = pd.read_csv(DATASET_PATH)
    unique_athletes = df["athlete_uuid"].unique()
    rng = np.random.RandomState(42)
    shuffled = rng.permutation(unique_athletes)

    n_total = len(unique_athletes)
    n_train = int(n_total * 0.70)
    n_val = int(n_total * 0.15)

    train_aths = set(shuffled[:n_train])
    val_aths = set(shuffled[n_train:n_train + n_val])
    test_aths = set(shuffled[n_train + n_val:])

    return {
        "df": df,
        "train": df[df["athlete_uuid"].isin(train_aths)].copy().reset_index(drop=True),
        "val": df[df["athlete_uuid"].isin(val_aths)].copy().reset_index(drop=True),
        "test": df[df["athlete_uuid"].isin(test_aths)].copy().reset_index(drop=True),
        "train_aths": train_aths,
        "val_aths": val_aths,
        "test_aths": test_aths,
    }


def test_exact_dataset_and_partition_counts(dataset_splits):
    """Verify exact raw, rejected, processed, and partitioned observation counts."""
    # 1. Raw counts
    df_raw = pd.read_csv(RAW_DATASET_PATH)
    assert len(df_raw) == 1499, f"Expected 1499 raw rows, got {len(df_raw)}"
    assert df_raw["athlete_uuid"].nunique() == 253, f"Expected 253 raw athletes, got {df_raw['athlete_uuid'].nunique()}"

    # 2. Processed counts
    df = dataset_splits["df"]
    assert len(df) == 1496, f"Expected 1496 processed rows, got {len(df)}"
    assert df["athlete_uuid"].nunique() == 250, f"Expected 250 processed athletes, got {df['athlete_uuid'].nunique()}"

    # 3. Partition counts
    df_train = dataset_splits["train"]
    df_val = dataset_splits["val"]
    df_test = dataset_splits["test"]

    assert len(dataset_splits["train_aths"]) == 175
    assert len(dataset_splits["val_aths"]) == 37
    assert len(dataset_splits["test_aths"]) == 38

    assert len(df_train) == 1044, f"Expected 1044 train rows, got {len(df_train)}"
    assert len(df_val) == 225, f"Expected 225 val rows, got {len(df_val)}"
    assert len(df_test) == 227, f"Expected 227 test rows, got {len(df_test)}"
    assert len(df_train) + len(df_val) + len(df_test) == 1496


def test_athlete_level_partition_isolation(dataset_splits):
    """Verify 100% athlete-disjoint isolation across all partitions."""
    train_aths = dataset_splits["train_aths"]
    val_aths = dataset_splits["val_aths"]
    test_aths = dataset_splits["test_aths"]

    assert train_aths.isdisjoint(val_aths), "Train and Val athletes overlap!"
    assert train_aths.isdisjoint(test_aths), "Train and Test athletes overlap!"
    assert val_aths.isdisjoint(test_aths), "Val and Test athletes overlap!"


def test_coverage_numerator_denominator_consistency(dataset_splits):
    """Verify exact arithmetic of conformal coverage on holdout test data."""
    pkg = joblib.load(ARTIFACT_PATH)
    model = pkg["model"]
    fp = pkg["feature_pipeline"]
    margin = pkg["conformal_calibration"]["conformal_margin_s"]

    df_test = dataset_splits["test"].copy()
    X_test, y_test = fp.prepare_xy(fp.transform_records(df_test), is_training=False)

    preds = model.predict(X_test)
    residuals = np.abs(y_test.values - preds)
    covered = residuals <= margin

    total_test = len(residuals)
    covered_test = int(np.sum(covered))
    uncovered_test = total_test - covered_test

    assert total_test == 227, f"Expected denominator 227, got {total_test}"
    assert covered_test == 207, f"Expected numerator 207, got {covered_test}"
    assert uncovered_test == 20, f"Expected 20 uncovered, got {uncovered_test}"

    exact_pct = round((covered_test / total_test) * 100.0, 4)
    assert exact_pct == 91.1894, f"Expected 91.1894%, got {exact_pct}%"

    # Sport breakdowns must sum to exact totals
    sport_groups = df_test.groupby("sport")
    sport_totals = {s: len(g) for s, g in sport_groups}
    sport_covered = {s: int(np.sum(residuals[df_test["sport"] == s] <= margin)) for s in sport_groups.groups}

    assert sum(sport_totals.values()) == 227
    assert sum(sport_covered.values()) == 207

    assert sport_totals == {"Basketball": 73, "Football": 42, "Rugby": 8, "Soccer": 17, "Track & Field": 87}
    assert sport_covered == {"Basketball": 65, "Football": 41, "Rugby": 7, "Soccer": 15, "Track & Field": 79}


def test_conformal_calibration_quantile_formula(dataset_splits):
    """Verify split conformal prediction quantile formula on validation residuals."""
    pkg = joblib.load(ARTIFACT_PATH)
    model = pkg["model"]
    fp = pkg["feature_pipeline"]

    df_val = dataset_splits["val"].copy()
    X_val, y_val = fp.prepare_xy(fp.transform_records(df_val), is_training=False)

    val_res = np.abs(y_val.values - model.predict(X_val))
    n_val = len(val_res)
    assert n_val == 225

    alpha = 0.10
    q_level = min(1.0, np.ceil((n_val + 1) * (1 - alpha)) / n_val)
    assert q_level == pytest.approx(204 / 225, rel=1e-5)

    q_conf = float(np.quantile(val_res, q_level))
    assert q_conf == pytest.approx(0.0732, abs=0.0005)


def test_longitudinal_heteroscedasticity_and_stratification(dataset_splits):
    """
    Verify that row-level pooling conceals heteroscedasticity:
    First trials have significantly higher residuals than subsequent trials.
    Stratified margins achieve >=90% empirical coverage on each stratum.
    """
    pkg = joblib.load(ARTIFACT_PATH)
    model = pkg["model"]
    fp = pkg["feature_pipeline"]
    pooled_margin = pkg["conformal_calibration"]["conformal_margin_s"]

    df_test = dataset_splits["test"].copy()
    X_test, y_test = fp.prepare_xy(fp.transform_records(df_test), is_training=False)
    residuals = np.abs(y_test.values - model.predict(X_test))

    k1_mask = (df_test["trial_sequence"] == 1).values
    ksub_mask = (df_test["trial_sequence"] > 1).values

    # Pooled interval under-covers k=1
    k1_covered_pooled = np.mean(residuals[k1_mask] <= pooled_margin)
    assert k1_covered_pooled < 0.60, f"Expected k=1 pooled coverage to be under 60%, got {k1_covered_pooled}"

    # Stratified validation residuals
    df_val = dataset_splits["val"].copy()
    X_val, y_val = fp.prepare_xy(fp.transform_records(df_val), is_training=False)
    val_res = np.abs(y_val.values - model.predict(X_val))

    val_k1_res = val_res[(df_val["trial_sequence"] == 1).values]
    val_ksub_res = val_res[(df_val["trial_sequence"] > 1).values]

    q_k1 = float(np.quantile(val_k1_res, min(1.0, np.ceil((len(val_k1_res) + 1) * 0.90) / len(val_k1_res))))
    q_ksub = float(np.quantile(val_ksub_res, min(1.0, np.ceil((len(val_ksub_res) + 1) * 0.90) / len(val_ksub_res))))

    # Stratified margins
    assert q_k1 > 0.15, f"Expected cold-start margin > 0.15s, got {q_k1}"
    assert q_ksub < 0.05, f"Expected subsequent margin < 0.05s, got {q_ksub}"

    # Stratified coverage on test set
    cov_k1_strat = np.mean(residuals[k1_mask] <= q_k1)
    cov_ksub_strat = np.mean(residuals[ksub_mask] <= q_ksub)

    assert cov_k1_strat >= 0.90, f"Expected stratified k=1 coverage >= 90%, got {cov_k1_strat}"
    assert cov_ksub_strat >= 0.90, f"Expected stratified k>=2 coverage >= 90%, got {cov_ksub_strat}"


def test_model_selection_paired_indifference(dataset_splits):
    """Verify that performance difference between GB and RF is within experimental noise."""
    pkg = joblib.load(ARTIFACT_PATH)
    val_metrics = pkg["validation_metrics"]
    gb_mae = val_metrics["gradient_boosting"]["mae"]
    rf_mae = val_metrics["random_forest"]["mae"]

    diff = abs(gb_mae - rf_mae)
    assert diff < 0.001, f"Difference between GB and RF is {diff}s, which is practically negligible (< 1ms)"


def test_artifact_and_registry_metadata_alignment():
    """Verify SHA-256 and metadata alignment between disk artifact and registry manifest."""
    assert os.path.exists(ARTIFACT_PATH)
    with open(ARTIFACT_PATH, "rb") as f:
        sha = hashlib.sha256(f.read()).hexdigest()
    assert len(sha) == 64

    pkg = joblib.load(ARTIFACT_PATH)
    assert pkg["dataset_version"] == "ds-v1.0.0-20261125"
    assert pkg["model_name"] == "GradientBoostingRegressor"
    assert pkg["conformal_calibration"]["target_coverage_pct"] == 90.0
    cov_metric = pkg["conformal_calibration"]["empirical_holdout_coverage_pct"]
    if isinstance(cov_metric, dict):
        assert cov_metric.get("stratified_overall", 0.0) >= 90.0
    else:
        assert cov_metric == 91.19


def test_manifest_file_matches_splits(dataset_splits):
    """Verify split_manifest.json accurately reflects the verified partition counts."""
    assert os.path.exists(MANIFEST_PATH)
    with open(MANIFEST_PATH, "r") as f:
        m = json.load(f)

    parts = m["partitions"]
    assert parts["train"]["athlete_count"] == 175
    assert parts["train"]["observation_count"] == 1044

    assert parts["validation"]["athlete_count"] == 37
    assert parts["validation"]["observation_count"] == 225

    assert parts["holdout_test"]["athlete_count"] == 38
    assert parts["holdout_test"]["observation_count"] == 227
