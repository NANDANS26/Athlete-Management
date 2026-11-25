"""
End-to-end ML data ingestion and validation pipeline.
Processes raw sports datasets, enforces biological bounds, validates temporal order,
and creates verified longitudinal datasets with cryptographic provenance.
"""

import csv
import json
import os
from datetime import datetime, timezone
from typing import List, Dict, Any, Tuple

from pydantic import ValidationError

from backend.ml.data.schemas import RawPerformanceRecord, LongitudinalTrialRecord
from backend.ml.data.normalization import (
    normalize_metric_code,
    convert_unit,
    calculate_bmi,
    parse_utc_timestamp,
)
from backend.ml.data.connectors import load_csv
from backend.ml.data.provenance import record_provenance_manifest, calculate_sha256


class IngestionPipeline:
    def __init__(self, dataset_name: str = "DS-01-ATH-SPRINT-COMBINE", version: str = "1.0.0"):
        self.dataset_name = dataset_name
        self.version = version
        self.raw_records: List[Dict[str, Any]] = []
        self.validated_records: List[RawPerformanceRecord] = []
        self.rejected_records: List[Dict[str, Any]] = []
        self.longitudinal_records: List[LongitudinalTrialRecord] = []

    def load_and_validate(self, raw_file_path: str) -> Tuple[int, int]:
        """Load raw CSV/JSON and validate every record through Pydantic schemas."""
        self.raw_records = load_csv(raw_file_path)
        self.validated_records = []
        self.rejected_records = []

        seen_keys = set()

        for idx, row in enumerate(self.raw_records):
            try:
                # 1. Normalization of codes and units
                raw_code = row.get("metric_code", "")
                norm_code = normalize_metric_code(raw_code)
                raw_val = float(row.get("metric_value", 0))
                raw_unit = row.get("unit", "")
                norm_val, norm_unit = convert_unit(raw_val, raw_unit, norm_code)
                norm_date = parse_utc_timestamp(row.get("test_date"))

                # 2. Duplicate detection
                dedup_key = (row.get("athlete_uuid"), norm_code, norm_date.isoformat())
                if dedup_key in seen_keys:
                    self.rejected_records.append({
                        "row_index": idx,
                        "data": row,
                        "reason": f"Duplicate record for composite key: {dedup_key}"
                    })
                    continue
                seen_keys.add(dedup_key)

                # 3. Pydantic validation
                record = RawPerformanceRecord(
                    athlete_uuid=str(row.get("athlete_uuid")),
                    sport=str(row.get("sport")),
                    position=str(row.get("position")),
                    gender=str(row.get("gender", "M")),
                    age=float(row.get("age")),
                    height_cm=float(row.get("height_cm")),
                    weight_kg=float(row.get("weight_kg")),
                    metric_code=norm_code,
                    metric_value=norm_val,
                    unit=norm_unit,
                    trial_sequence=int(row.get("trial_sequence", 1)),
                    test_date=norm_date,
                    days_rest=int(row.get("days_rest", 3)) if row.get("days_rest") else 3,
                    source=str(row.get("source", "open_benchmark_dataset_v1"))
                )
                self.validated_records.append(record)
            except (ValidationError, ValueError, Exception) as e:
                self.rejected_records.append({
                    "row_index": idx,
                    "data": row,
                    "reason": str(e)
                })

        return len(self.validated_records), len(self.rejected_records)

    def build_longitudinal_features(self) -> List[LongitudinalTrialRecord]:
        """
        Group by athlete, verify temporal order, and compute strictly backward-looking
        features (zero future leakage) for subsequent model training.
        """
        # Group records by (athlete_uuid, metric_code)
        grouped: Dict[Tuple[str, str], List[RawPerformanceRecord]] = {}
        for r in self.validated_records:
            k = (r.athlete_uuid, r.metric_code)
            if k not in grouped:
                grouped[k] = []
            grouped[k].append(r)

        self.longitudinal_records = []

        for (ath_id, code), trials in grouped.items():
            # Sort chronologically
            trials.sort(key=lambda x: x.test_date)
            first_date = trials[0].test_date

            history_vals = []
            for i, trial in enumerate(trials):
                days_since_first = (trial.test_date - first_date).total_seconds() / 86400.0
                days_since_prior = 0.0
                prior_val = None
                hist_mean = None
                hist_best = None

                if i > 0:
                    prior_trial = trials[i - 1]
                    days_since_prior = (trial.test_date - prior_trial.test_date).total_seconds() / 86400.0
                    prior_val = prior_trial.metric_value
                    hist_mean = round(sum(history_vals) / len(history_vals), 3)
                    # For sprint (lower is better): best is min. For jumps (higher is better): best is max.
                    if "SPRINT" in code or "SHUTTLE" in code:
                        hist_best = min(history_vals)
                    else:
                        hist_best = max(history_vals)

                bmi = calculate_bmi(trial.height_cm, trial.weight_kg)

                long_rec = LongitudinalTrialRecord(
                    athlete_uuid=trial.athlete_uuid,
                    sport=trial.sport,
                    position=trial.position,
                    gender=trial.gender,
                    age=trial.age,
                    height_cm=trial.height_cm,
                    weight_kg=trial.weight_kg,
                    bmi=bmi,
                    metric_code=trial.metric_code,
                    trial_sequence=i + 1,
                    test_date=trial.test_date,
                    days_since_first_trial=round(days_since_first, 1),
                    days_since_prior_trial=round(days_since_prior, 1),
                    prior_metric_value=prior_val,
                    historical_mean_metric=hist_mean,
                    historical_best_metric=hist_best,
                    days_rest=trial.days_rest,
                    target_metric_value=trial.metric_value,
                    source=trial.source
                )
                self.longitudinal_records.append(long_rec)
                history_vals.append(trial.metric_value)

        return self.longitudinal_records

    def save_processed_dataset(self, output_csv_path: str, output_manifest_path: str, raw_file_path: str) -> Dict[str, Any]:
        """Save normalized records to CSV and output the cryptographic provenance manifest."""
        os.makedirs(os.path.dirname(output_csv_path), exist_ok=True)
        
        fieldnames = [
            "athlete_uuid", "sport", "position", "gender", "age",
            "height_cm", "weight_kg", "bmi", "metric_code", "trial_sequence",
            "test_date", "days_since_first_trial", "days_since_prior_trial",
            "prior_metric_value", "historical_mean_metric", "historical_best_metric",
            "days_rest", "target_metric_value", "source"
        ]

        with open(output_csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for r in self.longitudinal_records:
                row_dict = r.model_dump()
                row_dict["test_date"] = r.test_date.isoformat()
                writer.writerow(row_dict)

        manifest = record_provenance_manifest(
            dataset_name=self.dataset_name,
            version=self.version,
            raw_file_path=raw_file_path,
            total_raw_rows=len(self.raw_records),
            valid_rows=len(self.validated_records),
            rejected_rows=len(self.rejected_records),
            error_summary=self.rejected_records,
            output_manifest_path=output_manifest_path
        )
        return manifest
