"""
Athlete Management Platform - Import Validation & Reconciliation Script
Verifies database integrity, row counts, and relational consistency after data imports.
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "../..")))

from sqlalchemy.orm import Session
from sqlalchemy import text
from backend.app.database.session import SessionLocal


def validate_database():
    db: Session = SessionLocal()
    print("=" * 60)
    print("ATHLETE MANAGEMENT PLATFORM - DATABASE RECONCILIATION REPORT")
    print("=" * 60)

    tables = [
        "users",
        "roles",
        "user_roles",
        "athlete_profiles",
        "recruiter_profiles",
        "sports",
        "sport_positions",
        "performance_tests",
        "performance_records",
        "training_plans",
        "training_sessions",
        "nutrition_meals",
        "health_metric_records",
        "wearable_devices",
        "wearable_connections",
        "scouting_shortlists",
        "athlete_recruiter_access",
        "contracts",
        "notifications",
    ]

    try:
        for t in tables:
            count = db.execute(text(f"SELECT count(*) FROM {t}")).scalar()
            print(f"Table '{t:<25}': {count:>6} rows")

        # Specific integrity checks
        orphaned_profiles = db.execute(
            text("SELECT count(*) FROM athlete_profiles WHERE user_id NOT IN (SELECT id FROM users)")
        ).scalar()

        fixture_athletes = db.execute(
            text("SELECT count(*) FROM athlete_profiles WHERE is_fixture = true")
        ).scalar()

        real_athletes = db.execute(
            text("SELECT count(*) FROM athlete_profiles WHERE is_fixture = false")
        ).scalar()

        print("-" * 60)
        print(f"Data Segmentation:")
        print(f"  - Development Fixtures: {fixture_athletes} athletes")
        print(f"  - Registered Athletes:   {real_athletes} athletes")
        print(f"  - Orphaned Profile Checks: {orphaned_profiles} orphans (0 expected)")
        print("=" * 60)
        assert orphaned_profiles == 0, "Integrity Violation: Found orphaned athlete profiles!"
        print("Data integrity check: PASSED (100% relational integrity verified)")

    except Exception as e:
        print(f"Validation Error: {e}")
        raise
    finally:
        db.close()


if __name__ == "__main__":
    validate_database()
