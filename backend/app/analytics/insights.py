"""
Athlete Management Platform - Deterministic Explainable Insights Engine
Generates transparent, rule-based sports science insights grounded in verified empirical data.
Eliminates hallucinated text and external LLM dependencies.
"""

from datetime import datetime, timezone, timedelta
from typing import Dict, Any, List, Optional
import uuid
from sqlalchemy.orm import Session
from sqlalchemy import select, desc

from backend.app.database.models.health import RecoveryRecord, WearableConnection
from backend.app.database.models.integrations import WearableActivity
from backend.app.database.models.analytics import AnalyticsInsight
from backend.app.integrations.workload import WorkloadEngine
from backend.app.analytics.longitudinal import LongitudinalAnalyticsService

INSIGHT_DISCLAIMER = (
    "Non-Causal Interpretive Notice: Insights are rule-based descriptive heuristics derived from "
    "empirical platform telemetry. They describe observed longitudinal patterns and do NOT assert "
    "causal physiological relationships or medical diagnoses."
)


class InsightsEngine:
    CALCULATION_VERSION = "1.0.0"

    @classmethod
    def generate_and_persist_insights(
        cls,
        db: Session,
        athlete_id: uuid.UUID,
    ) -> List[Dict[str, Any]]:
        insights: List[Dict[str, Any]] = []
        now = datetime.now(timezone.utc)

        # ----------------------------------------------------------------------
        # 1. Workload & ACWR Insights
        # ----------------------------------------------------------------------
        acwr_data = WorkloadEngine.calculate_acwr_for_athlete(db, athlete_id)
        if acwr_data.get("status") == "calculated":
            acwr = acwr_data.get("acwr")
            if acwr and acwr > 1.5:
                insights.append({
                    "category": "workload",
                    "severity": "warning",
                    "title": "Acute Workload Spike Detected",
                    "summary": (
                        f"Acute 7-day workload ({acwr_data['acute_load_7d']}) is {acwr}x higher than your "
                        f"28-day chronic baseline ({acwr_data['chronic_load_28d_weekly_avg']}). High workload spikes "
                        "warrant prioritized active recovery and sleep hygiene."
                    ),
                    "provenance": {
                        "metric": "ACWR",
                        "acute_window": "7_days",
                        "chronic_window": "28_days",
                        "acwr_ratio": acwr,
                    },
                })
            elif acwr and 0.8 <= acwr <= 1.3:
                insights.append({
                    "category": "workload",
                    "severity": "positive",
                    "title": "Optimal Training Load Balance",
                    "summary": (
                        f"Your current Acute:Chronic Workload Ratio ({acwr}) is within the optimal monitoring band "
                        "(0.8 - 1.3). Progression is well-proportioned."
                    ),
                    "provenance": {"metric": "ACWR", "acwr_ratio": acwr},
                })

        # ----------------------------------------------------------------------
        # 2. Recovery & Sleep Deficit Insights
        # ----------------------------------------------------------------------
        recent_recovery = db.scalars(
            select(RecoveryRecord)
            .where(
                RecoveryRecord.athlete_id == athlete_id,
                RecoveryRecord.recorded_at >= now - timedelta(days=7),
            )
            .order_by(desc(RecoveryRecord.recorded_at))
            .limit(5)
        ).all()

        if len(recent_recovery) >= 3:
            avg_sleep_score = sum(r.sleep_quality_pct or 75 for r in recent_recovery) / len(recent_recovery)
            if avg_sleep_score < 65:
                insights.append({
                    "category": "recovery",
                    "severity": "warning",
                    "title": "Low Sleep Quality Trend",
                    "summary": (
                        f"Average sleep quality over your last {len(recent_recovery)} logged sessions is {round(avg_sleep_score, 1)}%. "
                        "Sustained sleep deficiency may elevate perceived exertion and slow adaptation."
                    ),
                    "provenance": {"metric": "sleep_quality_pct", "samples_evaluated": len(recent_recovery)},
                })
            elif avg_sleep_score >= 85:
                insights.append({
                    "category": "recovery",
                    "severity": "positive",
                    "title": "Consistent High Recovery",
                    "summary": (
                        f"Excellent average recovery score ({round(avg_sleep_score, 1)}%) logged over recent sessions. "
                        "Physiological state indicates readiness for planned load."
                    ),
                    "provenance": {"metric": "recovery_score", "samples_evaluated": len(recent_recovery)},
                })

        # ----------------------------------------------------------------------
        # 3. Performance & Personal Best Insights
        # ----------------------------------------------------------------------
        pbs = LongitudinalAnalyticsService.get_personal_bests(db, athlete_id)
        fourteen_days_ago = (now - timedelta(days=14)).strftime("%Y-%m-%d")
        recent_pbs = [pb for pb in pbs if pb.get("achieved_at", "") >= fourteen_days_ago]

        for pb in recent_pbs:
            insights.append({
                "category": "performance",
                "severity": "positive",
                "title": f"New Personal Best: {pb['test_name']}",
                "summary": (
                    f"Set a verified personal record of {pb['value']} {pb['unit']} on {pb['achieved_at']}. "
                    f"Total recorded progressions: {pb['progression_count']}."
                ),
                "provenance": {"test_name": pb["test_name"], "value": pb["value"], "unit": pb["unit"]},
            })

        # ----------------------------------------------------------------------
        # 4. Telemetry Staleness Insights
        # ----------------------------------------------------------------------
        conns = db.scalars(
            select(WearableConnection).where(
                WearableConnection.athlete_id == athlete_id,
                WearableConnection.is_connected == True,
            )
        ).all()

        for c in conns:
            if c.last_synced_at and c.last_synced_at < now - timedelta(days=5):
                days_stale = (now - c.last_synced_at).days
                insights.append({
                    "category": "data_quality",
                    "severity": "info",
                    "title": f"Stale Sensor Connection: {c.device_type}",
                    "summary": (
                        f"{c.device_type.capitalize()} has not synchronized fresh telemetry in {days_stale} days. "
                        "Trigger a manual sync or reconnect device to update workload intelligence."
                    ),
                    "provenance": {"provider": c.device_type, "last_synced_at": c.last_synced_at.isoformat()},
                })

        # ----------------------------------------------------------------------
        # Persist generated insights into database
        # ----------------------------------------------------------------------
        formatted_results: List[Dict[str, Any]] = []
        for ins in insights:
            rec = AnalyticsInsight(
                athlete_id=athlete_id,
                category=ins["category"],
                severity=ins["severity"],
                title=ins["title"],
                summary=ins["summary"],
                calculation_version=cls.CALCULATION_VERSION,
                provenance_data=ins.get("provenance"),
            )
            db.add(rec)
            formatted_results.append({
                "category": ins["category"],
                "severity": ins["severity"],
                "title": ins["title"],
                "summary": ins["summary"],
                "calculation_version": cls.CALCULATION_VERSION,
                "provenance": ins.get("provenance"),
                "disclaimer": INSIGHT_DISCLAIMER,
            })

        db.commit()
        return formatted_results
