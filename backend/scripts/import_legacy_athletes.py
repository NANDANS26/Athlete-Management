"""
Athlete Management Platform - Legacy Athlete Fixture Import Script
Imports athletes from src/components/config/athlete.json into PostgreSQL.
Maintains idempotency, schema validation, and marks records as development fixtures.
"""

import os
import sys
import json
import argparse
import uuid
from datetime import datetime, timezone

# Ensure project root is on sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from sqlalchemy.orm import Session
from backend.app.database.session import SessionLocal
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.sport import Sport, SportPosition
from backend.app.database.models.performance import PerformanceTest, PerformanceRecord
from backend.app.core.security import hash_password


STANDARD_TESTS = [
    {"name": "Bench Press", "code": "bench_press", "category": "strength", "unit": "kg"},
    {"name": "Squat", "code": "squat", "category": "strength", "unit": "kg"},
    {"name": "Deadlift", "code": "deadlift", "category": "strength", "unit": "kg"},
    {"name": "Sprint Time", "code": "sprint_time", "category": "speed", "unit": "sec"},
    {"name": "Vertical Jump", "code": "vertical_jump", "category": "power", "unit": "cm"},
    {"name": "Max Running Distance", "code": "max_running_distance", "category": "endurance", "unit": "km"},
]


def seed_standard_tests(db: Session, dry_run: bool = False) -> dict:
    test_map = {}
    for t in STANDARD_TESTS:
        existing = db.query(PerformanceTest).filter(PerformanceTest.code == t["code"]).first()
        if not existing:
            if not dry_run:
                test_obj = PerformanceTest(**t)
                db.add(test_obj)
                db.flush()
                test_map[t["code"]] = test_obj.id
            else:
                test_map[t["code"]] = 0
        else:
            test_map[t["code"]] = existing.id
    return test_map


def import_legacy_athletes(json_path: str, dry_run: bool = False):
    if not os.path.exists(json_path):
        print(f"Error: Dataset not found at {json_path}")
        return

    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    db: Session = SessionLocal()
    try:
        athlete_role = db.query(Role).filter(Role.name == "athlete").first()
        if not athlete_role:
            print("Error: 'athlete' role not found in database. Run migrations first.")
            return

        test_map = seed_standard_tests(db, dry_run)

        total_read = 0
        imported_count = 0
        skipped_count = 0
        perf_records_count = 0

        for sport_name, athletes in data.items():
            # Ensure Sport exists
            sport_obj = db.query(Sport).filter(Sport.name == sport_name).first()
            if not sport_obj and not dry_run:
                sport_obj = Sport(name=sport_name, category="team", description=f"{sport_name} discipline")
                db.add(sport_obj)
                db.flush()

            for item in athletes:
                total_read += 1
                name = item.get("Name", "Unknown Athlete").strip()
                position_name = item.get("Position", "Athlete").strip()
                gender = item.get("Gender", "Not Specified")
                height = float(item.get("Height (cm)", 0))
                weight = float(item.get("Weight (kg)", 0))
                body_fat = float(item.get("Body Fat (%)", 0)) if item.get("Body Fat (%)") is not None else None
                experience = int(item.get("Experience (Years)", 0))
                city = item.get("Place", "Unknown")
                awards = item.get("Awards")
                image = item.get("Image", "")

                # Synthetic unique email for development fixture
                slug = name.lower().replace(" ", ".")
                email = f"fixture.{slug}.{uuid.uuid5(uuid.NAMESPACE_DNS, f'{sport_name}-{name}').hex[:6]}@athlete-mgmt.dev"

                # Check if already imported
                existing_user = db.query(User).filter(User.email == email).first()
                if existing_user:
                    skipped_count += 1
                    continue

                if dry_run:
                    imported_count += 1
                    continue

                # Ensure Sport Position exists
                if sport_obj:
                    pos_obj = db.query(SportPosition).filter(
                        SportPosition.sport_id == sport_obj.id,
                        SportPosition.name == position_name
                    ).first()
                    if not pos_obj:
                        pos_obj = SportPosition(sport_id=sport_obj.id, name=position_name)
                        db.add(pos_obj)
                        db.flush()

                # Create fixture User
                user = User(
                    email=email,
                    password_hash=hash_password("DevFixturePass123!"),
                    full_name=name,
                    is_active=True,
                    is_verified=True,
                )
                db.add(user)
                db.flush()

                # Assign role
                db.add(UserRole(user_id=user.id, role_id=athlete_role.id))

                # Create AthleteProfile
                profile = AthleteProfile(
                    user_id=user.id,
                    sport=sport_name,
                    position=position_name,
                    gender=gender,
                    height_cm=height,
                    weight_kg=weight,
                    body_fat=body_fat,
                    country="Global",
                    city=city,
                    experience_years=experience,
                    bio=f"Competitive {sport_name} athlete playing {position_name}. {awards if awards else ''}".strip(),
                    profile_image_url=image,
                    verification_status="verified",
                    onboarding_completed=True,
                    schedule_set=True,
                    is_fixture=True,
                )
                db.add(profile)
                db.flush()

                # Record physical benchmark test results
                perf_metrics = [
                    ("bench_press", "Bench Press (kg)"),
                    ("squat", "Squat (kg)"),
                    ("deadlift", "Deadlift (kg)"),
                    ("sprint_time", "Sprint Time (sec)"),
                    ("vertical_jump", "Vertical Jump (cm)"),
                    ("max_running_distance", "Max Running Distance (km)"),
                ]

                for code, json_key in perf_metrics:
                    val = item.get(json_key)
                    if val is not None:
                        val_float = float(val)
                        t_id = test_map.get(code)
                        unit = next((t["unit"] for t in STANDARD_TESTS if t["code"] == code), "pts")
                        p_rec = PerformanceRecord(
                            athlete_id=profile.id,
                            test_id=t_id,
                            test_name=json_key.split(" (")[0],
                            metric_value=val_float,
                            unit=unit,
                            source="legacy_fixture",
                            verified=True,
                        )
                        db.add(p_rec)
                        perf_records_count += 1

                imported_count += 1

        if not dry_run:
            db.commit()
            print("Import committed successfully to PostgreSQL.")
        else:
            print("DRY RUN: No database changes were made.")

        print(f"Summary Report:")
        print(f"- Total records parsed: {total_read}")
        print(f"- Athletes imported: {imported_count}")
        print(f"- Athletes skipped (already existing): {skipped_count}")
        print(f"- Performance records created: {perf_records_count}")

    except Exception as e:
        db.rollback()
        print(f"Error during import: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import legacy athlete fixture data")
    parser.add_argument("--path", default="src/components/config/athlete.json", help="Path to athlete.json")
    parser.add_argument("--dry-run", action="store_true", help="Execute without committing to database")
    args = parser.parse_args()

    import_legacy_athletes(args.path, dry_run=args.dry_run)
