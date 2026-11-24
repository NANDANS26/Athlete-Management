"""
Athlete Management Platform - Legacy Health Telemetry Import Adapter
Maps Realtime Database and Firestore health metrics snapshots into historical observation records.
Ensures zero overwriting of historical telemetry and supports dry-run validation.
"""

import os
import sys
import json
import argparse
import uuid
from datetime import datetime, timezone

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from sqlalchemy.orm import Session
from backend.app.database.session import SessionLocal
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.health import HealthMetricRecord


METRIC_MAPPING = [
    ("heartRate", "heart_rate", "bpm"),
    ("steps", "step_count", "steps"),
    ("calories", "active_calories", "kcal"),
    ("sleep", "sleep_duration", "hours"),
    ("hydration", "hydration_score", "%"),
    ("stress", "stress_score", "%"),
    ("distance", "distance_traveled", "km"),
    ("activeMinutes", "active_minutes", "min"),
]


def import_legacy_health(source_file: str, dry_run: bool = False):
    if not os.path.exists(source_file):
        print(f"Notice: Source file '{source_file}' not found. Tooling ready for RTDB/Firestore export imports.")
        return

    with open(source_file, "r", encoding="utf-8") as f:
        data = json.load(f)

    db: Session = SessionLocal()
    try:
        observations_imported = 0
        items = data if isinstance(data, list) else [data]

        for entry in items:
            athlete_id_str = entry.get("userId") or entry.get("athlete_id")
            if not athlete_id_str:
                continue

            try:
                athlete_uuid = uuid.UUID(athlete_id_str)
            except ValueError:
                athlete = db.query(AthleteProfile).first()
                if not athlete:
                    continue
                athlete_uuid = athlete.id

            recorded_at_str = entry.get("timestamp")
            if recorded_at_str:
                try:
                    recorded_at = datetime.fromisoformat(recorded_at_str.replace("Z", "+00:00"))
                except Exception:
                    recorded_at = datetime.now(timezone.utc)
            else:
                recorded_at = datetime.now(timezone.utc)

            for old_key, new_code, unit in METRIC_MAPPING:
                val = entry.get(old_key)
                if val is not None and isinstance(val, (int, float)):
                    if not dry_run:
                        record = HealthMetricRecord(
                            athlete_id=athlete_uuid,
                            metric_code=new_code,
                            value=float(val),
                            unit=unit,
                            recorded_at=recorded_at,
                            source=entry.get("source", "legacy_export"),
                            data_quality="raw",
                        )
                        db.add(record)
                    observations_imported += 1

        if not dry_run:
            db.commit()
            print(f"Health telemetry import committed: {observations_imported} observations.")
        else:
            print(f"DRY RUN: {observations_imported} observations would be imported.")

    except Exception as e:
        db.rollback()
        print(f"Error importing health telemetry: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import legacy health metrics")
    parser.add_argument("--source", default="legacy_health_export.json", help="Path to JSON file")
    parser.add_argument("--dry-run", action="store_true", help="Dry run mode")
    args = parser.parse_args()

    import_legacy_health(args.source, dry_run=args.dry_run)
