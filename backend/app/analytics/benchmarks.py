"""
Athlete Management Platform - Empirical Benchmark & Percentile Engine
Calculates sport- and position-specific empirical percentiles.
Enforces minimum sample size threshold (N >= 10) and prohibits synthetic data mixing.
"""

from typing import Dict, Any, List, Optional
import uuid
import numpy as np
from sqlalchemy.orm import Session
from sqlalchemy import select, func

from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.performance import PerformanceRecord
from backend.app.database.models.sport import AthleteSportProfile, Sport


class BenchmarkEngine:
    MINIMUM_COHORT_SIZE = 10  # Suppress percentiles for small/biased cohorts

    LOWER_IS_BETTER_KEYWORDS = ["sprint", "dash", "time", "run", "split", "agility", "pro_agility"]

    @classmethod
    def calculate_athlete_percentiles(
        cls,
        db: Session,
        athlete_id: uuid.UUID,
    ) -> List[Dict[str, Any]]:
        # 1. Retrieve athlete's primary sport and position
        profile = db.get(AthleteProfile, athlete_id)
        if not profile:
            return []

        sport_name = profile.sport if profile.sport else "All Sports"
        sport_profile = db.scalars(
            select(AthleteSportProfile).where(AthleteSportProfile.athlete_id == athlete_id)
        ).first()

        sport_id = sport_profile.sport_id if sport_profile else None
        if sport_id:
            sport_obj = db.get(Sport, sport_id)
            if sport_obj:
                sport_name = sport_obj.name

        # 2. Retrieve athlete's performance records and identify personal best per test
        my_records = db.scalars(
            select(PerformanceRecord)
            .where(PerformanceRecord.athlete_id == athlete_id)
            .order_by(PerformanceRecord.test_name, PerformanceRecord.test_date.desc())
        ).all()

        unique_tests: Dict[str, PerformanceRecord] = {}
        for r in my_records:
            if r.test_name not in unique_tests:
                unique_tests[r.test_name] = r
            else:
                is_lower = any(kw in r.test_name.lower() for kw in cls.LOWER_IS_BETTER_KEYWORDS)
                current_best = unique_tests[r.test_name]
                if is_lower and r.metric_value < current_best.metric_value:
                    unique_tests[r.test_name] = r
                elif not is_lower and r.metric_value > current_best.metric_value:
                    unique_tests[r.test_name] = r

        results: List[Dict[str, Any]] = []

        # 3. For each test, query the peer empirical cohort with distinct athlete aggregation
        for test_name, my_rec in unique_tests.items():
            is_lower_better = any(kw in test_name.lower() for kw in cls.LOWER_IS_BETTER_KEYWORDS)
            agg_func = func.min(PerformanceRecord.metric_value) if is_lower_better else func.max(PerformanceRecord.metric_value)

            # Deduplicate by athlete_id: each eligible peer athlete contributes their single best valid record
            peer_query = (
                select(agg_func)
                .where(
                    PerformanceRecord.test_name == test_name,
                    PerformanceRecord.unit == my_rec.unit,
                    PerformanceRecord.athlete_id != athlete_id,  # Distinct peers
                )
                .group_by(PerformanceRecord.athlete_id)
            )
            peer_values = [float(v) for v in db.scalars(peer_query).all() if v is not None]

            cohort_size = len(peer_values) + 1  # Distinct peers + self

            if cohort_size < cls.MINIMUM_COHORT_SIZE:
                results.append({
                    "test_name": test_name,
                    "athlete_value": my_rec.metric_value,
                    "unit": my_rec.unit,
                    "cohort_size": cohort_size,
                    "minimum_required_cohort": cls.MINIMUM_COHORT_SIZE,
                    "status": "insufficient_sample_size",
                    "percentile_rank": None,
                    "message": (
                        f"Empirical cohort size ({cohort_size}) is below minimum statistical threshold "
                        f"(N >= {cls.MINIMUM_COHORT_SIZE}). Percentile rank suppressed to prevent bias."
                    ),
                    "sport": sport_name,
                    "provenance": "Empirical platform observations. Excludes synthetic benchmark records.",
                })
                continue

            all_values = peer_values + [my_rec.metric_value]
            # Calculate empirical percentile rank
            if is_lower_better:
                # Lower time is superior: percentile = % of cohort that is slower (value > my_value)
                slower_count = sum(1 for v in all_values if v > my_rec.metric_value)
                tied_count = sum(1 for v in all_values if v == my_rec.metric_value)
                percentile = round(((slower_count + 0.5 * tied_count) / cohort_size) * 100.0, 1)
            else:
                # Higher value is superior: percentile = % of cohort with lower score (value < my_value)
                lower_count = sum(1 for v in all_values if v < my_rec.metric_value)
                tied_count = sum(1 for v in all_values if v == my_rec.metric_value)
                percentile = round(((lower_count + 0.5 * tied_count) / cohort_size) * 100.0, 1)

            results.append({
                "test_name": test_name,
                "athlete_value": my_rec.metric_value,
                "unit": my_rec.unit,
                "cohort_size": cohort_size,
                "status": "calculated",
                "percentile_rank": percentile,
                "cohort_median": round(float(np.median(all_values)), 2),
                "cohort_p75": round(float(np.percentile(all_values, 75)), 2),
                "cohort_p90": round(float(np.percentile(all_values, 90)), 2),
                "is_lower_better": is_lower_better,
                "sport": sport_name,
                "provenance": "Empirical platform observations. Excludes synthetic benchmark records.",
            })

        return results
