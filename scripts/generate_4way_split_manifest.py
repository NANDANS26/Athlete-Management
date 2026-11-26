"""
Generates the four-way athlete-disjoint split manifest (Fitting, Selection, Calibration, Evaluation)
and updates backend/ml/data/processed/split_manifest.json and split_manifest_4way.json.
"""

import json
import hashlib
from datetime import datetime, timezone
import pandas as pd
import numpy as np

DATASET_PATH = "backend/ml/data/processed/validated_longitudinal_dataset.csv"
SPLIT_MANIFEST_PATH = "backend/ml/data/processed/split_manifest.json"
FOUR_WAY_MANIFEST_PATH = "backend/ml/data/processed/split_manifest_4way.json"


def generate_manifest():
    df = pd.read_csv(DATASET_PATH)
    with open(DATASET_PATH, "rb") as f:
        dataset_sha256 = hashlib.sha256(f.read()).hexdigest()

    unique_athletes = df["athlete_uuid"].unique()
    rng = np.random.RandomState(42)
    shuffled = rng.permutation(unique_athletes)

    n_fit, n_sel, n_cal, n_eval = 137, 37, 37, 39
    fit_athletes = list(shuffled[:n_fit])
    sel_athletes = list(shuffled[n_fit : n_fit + n_sel])
    cal_athletes = list(shuffled[n_fit + n_sel : n_fit + n_sel + n_cal])
    eval_athletes = list(shuffled[n_fit + n_sel + n_cal :])

    # Disjointness checks
    s_fit, s_sel, s_cal, s_eval = set(fit_athletes), set(sel_athletes), set(cal_athletes), set(eval_athletes)
    assert len(s_fit & s_sel) == 0
    assert len(s_fit & s_cal) == 0
    assert len(s_fit & s_eval) == 0
    assert len(s_sel & s_cal) == 0
    assert len(s_sel & s_eval) == 0
    assert len(s_cal & s_eval) == 0
    assert len(s_fit) + len(s_sel) + len(s_cal) + len(s_eval) == 250

    def get_partition_stats(athlete_list):
        sub_df = df[df["athlete_uuid"].isin(set(athlete_list))].copy()
        trial_seq_dist = {str(k): int(v) for k, v in sub_df["trial_sequence"].value_counts().sort_index().items()}
        sport_dist = {str(k): int(v) for k, v in sub_df["sport"].value_counts().items()}
        gender_dist = {str(k): int(v) for k, v in sub_df["gender"].value_counts().items()}
        return {
            "athlete_count": len(athlete_list),
            "observation_count": len(sub_df),
            "trial_sequence_distribution": trial_seq_dist,
            "sport_distribution": sport_dist,
            "gender_distribution": gender_dist,
            "athlete_ids": athlete_list
        }

    partitions_4way = {
        "fitting": get_partition_stats(fit_athletes),
        "selection": get_partition_stats(sel_athletes),
        "calibration": get_partition_stats(cal_athletes),
        "evaluation": get_partition_stats(eval_athletes)
    }

    manifest_4way = {
        "manifest_version": "2.0.0-phase5-consolidated",
        "dataset_name": "validated_longitudinal_dataset.csv",
        "dataset_sha256": dataset_sha256,
        "created_at": datetime.now(timezone.utc).isoformat(),
        "total_unique_athletes": len(unique_athletes),
        "total_observations": len(df),
        "random_seed": 42,
        "split_ratios_target": {
            "fitting": 0.548,
            "selection": 0.148,
            "calibration": 0.148,
            "evaluation": 0.156
        },
        "target_athlete_counts": {
            "fitting": 137,
            "selection": 37,
            "calibration": 37,
            "evaluation": 39
        },
        "actual_observation_counts": {
            "fitting": partitions_4way["fitting"]["observation_count"],
            "selection": partitions_4way["selection"]["observation_count"],
            "calibration": partitions_4way["calibration"]["observation_count"],
            "evaluation": partitions_4way["evaluation"]["observation_count"]
        },
        "partitions": partitions_4way
    }

    with open(FOUR_WAY_MANIFEST_PATH, "w") as f:
        json.dump(manifest_4way, f, indent=2)

    with open(FOUR_WAY_MANIFEST_PATH, "rb") as f:
        manifest_4way_sha256 = hashlib.sha256(f.read()).hexdigest()

    print(f"Generated {FOUR_WAY_MANIFEST_PATH} (SHA-256: {manifest_4way_sha256})")

    # Update split_manifest.json to include four_way_partitions while preserving legacy partitions
    with open(SPLIT_MANIFEST_PATH, "r") as f:
        existing_manifest = json.load(f)

    existing_manifest["manifest_version"] = "2.0.0-phase5-consolidated"
    existing_manifest["updated_at"] = datetime.now(timezone.utc).isoformat()
    existing_manifest["dataset_sha256"] = dataset_sha256
    existing_manifest["four_way_partitions"] = partitions_4way
    existing_manifest["four_way_manifest_sha256"] = manifest_4way_sha256

    with open(SPLIT_MANIFEST_PATH, "w") as f:
        json.dump(existing_manifest, f, indent=2)

    with open(SPLIT_MANIFEST_PATH, "rb") as f:
        split_manifest_sha256 = hashlib.sha256(f.read()).hexdigest()

    print(f"Updated {SPLIT_MANIFEST_PATH} (SHA-256: {split_manifest_sha256})")
    print("4-Way Partition Summary:")
    for name, p in partitions_4way.items():
        print(f"  {name.upper()}: athletes={p['athlete_count']}, rows={p['observation_count']}")


if __name__ == "__main__":
    generate_manifest()
