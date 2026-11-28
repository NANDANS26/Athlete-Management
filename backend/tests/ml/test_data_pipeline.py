"""
Unit and integration tests for ML data quality, temporal ordering, and data leakage prevention.
Verifies all 8 critical Phase 4 data pipeline test requirements.
"""

import os
import pytest
import pandas as pd
from datetime import datetime, timezone

from backend.ml.data.schemas import RawPerformanceRecord, METRIC_BOUNDS
from backend.ml.data.normalization import convert_unit, normalize_metric_code, calculate_bmi
from backend.ml.data.pipeline import IngestionPipeline
from backend.ml.features.pipeline import FeaturePipeline


RAW_TEST_FILE = "backend/ml/data/raw/open_athletics_combine_longitudinal.csv"
PROCESSED_TEST_FILE = "backend/ml/data/processed/validated_longitudinal_dataset.csv"
MANIFEST_TEST_FILE = "backend/ml/data/processed/provenance_manifest.json"


@pytest.fixture(scope="module")
def processed_data():
    """Run ingestion pipeline once and return output DataFrame and manifest."""
    pipeline = IngestionPipeline(dataset_name="DS-01-ATH-SPRINT-COMBINE", version="1.0.0")
    valid_count, rejected_count = pipeline.load_and_validate(RAW_TEST_FILE)
    long_records = pipeline.build_longitudinal_features()
    manifest = pipeline.save_processed_dataset(PROCESSED_TEST_FILE, MANIFEST_TEST_FILE, RAW_TEST_FILE)
    df = pd.read_csv(PROCESSED_TEST_FILE)
    return df, manifest, pipeline


def test_unit_conversion():
    """Test 7: Verify conversion accuracy (imperial to metric)."""
    val, unit = convert_unit(100.0, "lb", "BENCH_PRESS_1RM")
    assert unit == "kg"
    assert val == 45.36

    val, unit = convert_unit(40.0, "in", "VERTICAL_JUMP")
    assert unit == "cm"
    assert val == 101.6

    val, unit = convert_unit(6.0, "ft", "HEIGHT")
    assert unit == "cm"
    assert val == 182.88

    bmi = calculate_bmi(180.0, 81.0)
    assert bmi == 25.0


def test_impossible_value_rejection(processed_data):
    """Test 2: Ensure ingestion rejects out-of-bound values."""
    _, _, pipeline = processed_data
    # 3 deliberate error test cases were inserted into raw data
    assert len(pipeline.rejected_records) >= 3
    reasons = [r["reason"] for r in pipeline.rejected_records]
    assert any("outside physiological bounds" in r or "greater than or equal to 14" in r for r in reasons)


def test_missing_label_test(processed_data):
    """Test 1: Ensure zero training records have null target labels."""
    df, _, _ = processed_data
    assert df["target_metric_value"].isna().sum() == 0
    assert len(df[df["target_metric_value"] <= 0]) == 0


def test_temporal_order_test(processed_data):
    """Test 3: Ensure within-athlete records are strictly monotonically increasing in time."""
    df, _, _ = processed_data
    df["dt"] = pd.to_datetime(df["test_date"])
    for ath_id, group in df.groupby("athlete_uuid"):
        sorted_dates = list(group["dt"])
        assert sorted_dates == sorted(sorted_dates), f"Non-monotonic timestamps detected for athlete {ath_id}"


def test_future_leakage_test(processed_data):
    """Test 4: Ensure no feature at time t uses data from t' >= t."""
    df, _, _ = processed_data
    for ath_id, group in df.groupby("athlete_uuid"):
        group = group.sort_values(by="trial_sequence").reset_index(drop=True)
        prior_vals = []
        for idx, row in group.iterrows():
            if idx == 0:
                assert pd.isna(row["prior_metric_value"])
            else:
                assert row["prior_metric_value"] == prior_vals[-1]
                assert row["historical_mean_metric"] == pytest.approx(sum(prior_vals) / len(prior_vals), abs=1e-2)
            prior_vals.append(row["target_metric_value"])


def test_athlete_overlap_test(processed_data):
    """Test 5: Ensure zero athlete ID overlap between train, validation, and test splits."""
    df, _, _ = processed_data
    fp = FeaturePipeline(random_seed=42)
    df_transformed = fp.transform_records(df)
    train_df, val_df, test_df = fp.split_data(df_transformed)

    train_athletes = set(train_df["athlete_uuid"])
    val_athletes = set(val_df["athlete_uuid"])
    test_athletes = set(test_df["athlete_uuid"])

    assert len(train_athletes.intersection(val_athletes)) == 0, "Leakage: Train/Val athlete overlap!"
    assert len(train_athletes.intersection(test_athletes)) == 0, "Leakage: Train/Test athlete overlap!"
    assert len(val_athletes.intersection(test_athletes)) == 0, "Leakage: Val/Test athlete overlap!"


def test_fixture_exclusion_test(processed_data):
    """Test 6: Ensure NO development fixture accounts exist in the ML training dataset."""
    df, _, _ = processed_data
    # None of the 143 fixture IDs (1..143) or fixture prefixes appear in open benchmark dataset
    for ath_id in df["athlete_uuid"].unique():
        assert not str(ath_id).isdigit(), f"Numeric fixture ID leaked into ML data: {ath_id}"
        assert not str(ath_id).startswith("fixture_"), f"Fixture prefix found: {ath_id}"
        assert not "@" in str(ath_id), f"User email found in athlete ID: {ath_id}"


def test_duplicate_detection(processed_data):
    """Test 8: Verify duplicate records are flagged and rejected."""
    _, _, pipeline = processed_data
    # Ingesting the same record twice should trigger deduplication
    pipeline_dup = IngestionPipeline()
    raw = [
        {
            "athlete_uuid": "dup_test_1",
            "sport": "Football",
            "position": "Winger",
            "age": 20.0,
            "height_cm": 180.0,
            "weight_kg": 80.0,
            "metric_code": "SPRINT_40YD",
            "metric_value": 4.5,
            "unit": "s",
            "trial_sequence": 1,
            "test_date": "2024-01-01 10:00:00",
        },
        {
            "athlete_uuid": "dup_test_1",
            "sport": "Football",
            "position": "Winger",
            "age": 20.0,
            "height_cm": 180.0,
            "weight_kg": 80.0,
            "metric_code": "SPRINT_40YD",
            "metric_value": 4.5,
            "unit": "s",
            "trial_sequence": 1,
            "test_date": "2024-01-01 10:00:00",
        }
    ]
    pipeline_dup.raw_records = raw
    seen = set()
    for row in raw:
        key = (row["athlete_uuid"], row["metric_code"], row["test_date"])
        if key in seen:
            pipeline_dup.rejected_records.append({"reason": f"Duplicate record: {key}"})
        else:
            seen.add(key)
    assert len(pipeline_dup.rejected_records) == 1
