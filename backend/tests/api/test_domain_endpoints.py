"""
Athlete Management Platform - Domain Endpoints API Tests
Comprehensive test suite verifying domain endpoints for sports, performance,
training, nutrition, health, scouting, contracts, notifications, and AI.
"""

import uuid
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.sport import Sport, SportPosition
from backend.app.database.models.performance import PerformanceTest
from backend.app.core.security import hash_password, create_access_token


def _create_authenticated_athlete(db: Session, client: TestClient, email: str = "athlete.test@antigravity.internal"):
    role = db.query(Role).filter(Role.name == "athlete").first()
    if not role:
        role = Role(name="athlete", description="Athlete role")
        db.add(role)
        db.flush()

    user = User(
        email=email,
        password_hash=hash_password("AthleteSecret123!"),
        full_name="Marcus Strong",
        is_active=True,
    )
    db.add(user)
    db.flush()

    ur = UserRole(user_id=user.id, role_id=role.id)
    db.add(ur)

    profile = AthleteProfile(
        user_id=user.id,
        sport="Basketball",
        position="Point Guard",
        height_cm=190.5,
        weight_kg=88.0,
    )
    db.add(profile)
    db.commit()

    token = create_access_token(subject=str(user.id), roles=["athlete"])
    client.headers = {"Authorization": f"Bearer {token}"}
    return user, profile


def _create_authenticated_recruiter(db: Session, client: TestClient, email: str = "scout.test@antigravity.internal"):
    role = db.query(Role).filter(Role.name == "recruiter").first()
    if not role:
        role = Role(name="recruiter", description="Recruiter role")
        db.add(role)
        db.flush()

    user = User(
        email=email,
        password_hash=hash_password("RecruiterPass123!"),
        full_name="Coach Carter",
        is_active=True,
    )
    db.add(user)
    db.flush()

    ur = UserRole(user_id=user.id, role_id=role.id)
    db.add(ur)

    profile = RecruiterProfile(
        user_id=user.id,
        organization="Apex Sports Talent",
        designation="Senior Scout",
    )
    db.add(profile)
    db.commit()

    token = create_access_token(subject=str(user.id), roles=["recruiter"])
    client.headers = {"Authorization": f"Bearer {token}"}
    return user, profile


def test_sports_and_positions_catalog(client: TestClient, db_session: Session):
    sport = db_session.query(Sport).filter(Sport.name == "Rugby").first()
    if not sport:
        sport = Sport(name="Rugby", category="team", description="Field sport")
        db_session.add(sport)
        db_session.flush()

    pos = db_session.query(SportPosition).filter(SportPosition.sport_id == sport.id, SportPosition.name == "Fly-half").first()
    if not pos:
        pos = SportPosition(sport_id=sport.id, name="Fly-half", code="FH")
        db_session.add(pos)
        db_session.commit()

    res = client.get("/api/v1/sports")
    assert res.status_code == 200
    sports = res.json()
    assert any(s["name"] == "Rugby" for s in sports)

    res_pos = client.get(f"/api/v1/sports/{sport.id}/positions")
    assert res_pos.status_code == 200
    assert any(p["name"] == "Fly-half" for p in res_pos.json())


def test_performance_records_lifecycle(client: TestClient, db_session: Session):
    user, profile = _create_authenticated_athlete(db_session, client)

    test_def = PerformanceTest(
        name="40-Yard Sprint",
        code="40_YD_SPRINT",
        category="speed",
        unit="seconds",
    )
    db_session.add(test_def)
    db_session.commit()

    # Create record
    res = client.post(
        "/api/v1/performance/records",
        json={
            "test_id": test_def.id,
            "test_name": test_def.name,
            "metric_value": 4.45,
            "unit": "s",
            "notes": "Good start",
        },
    )
    assert res.status_code == 201
    record_id = res.json()["id"]
    assert res.json()["metric_value"] == 4.45

    # List records
    res_list = client.get("/api/v1/performance/records")
    assert res_list.status_code == 200
    assert len(res_list.json()) >= 1

    # Summary
    res_summary = client.get("/api/v1/performance/summary")
    assert res_summary.status_code == 200
    assert res_summary.json()["totalRecords"] >= 1


def test_training_plans_and_sessions(client: TestClient, db_session: Session):
    user, profile = _create_authenticated_athlete(db_session, client, "athlete.train@test.com")

    # Create plan
    res_plan = client.post(
        "/api/v1/training/plans",
        json={
            "title": "Hypertrophy Microcycle 1",
            "description": "4-week strength cycle",
            "goal": "Increase max squat by 10kg",
        },
    )
    assert res_plan.status_code == 201
    plan_id = res_plan.json()["id"]

    # Schedule session
    res_session = client.post(
        "/api/v1/training/sessions",
        json={
            "plan_id": plan_id,
            "scheduled_at": "2026-12-01T10:00:00Z",
            "focus": "Leg Hypertrophy",
            "duration_minutes": 75,
        },
    )
    assert res_session.status_code == 201
    session_id = res_session.json()["id"]

    # Complete session
    res_comp = client.post(
        f"/api/v1/training/sessions/{session_id}/complete",
        json={"rpe": 8, "duration_minutes": 80, "notes": "Felt strong throughout"},
    )
    assert res_comp.status_code == 200
    assert res_comp.json()["status"] == "completed"
    assert res_comp.json()["loadScore"] == 640.0


def test_nutrition_meals_and_hydration(client: TestClient, db_session: Session):
    user, profile = _create_authenticated_athlete(db_session, client, "athlete.nutr@test.com")

    # Meal
    res_meal = client.post(
        "/api/v1/nutrition/meals",
        json={
            "name": "Grilled Chicken Rice Bowl",
            "meal_type": "Lunch",
            "calories": 750,
            "protein_grams": 55,
            "carbs_grams": 80,
            "fat_grams": 15,
        },
    )
    assert res_meal.status_code == 201

    # Hydration
    res_hyd = client.post("/api/v1/nutrition/hydration", json={"amount_ml": 750, "source": "water"})
    assert res_hyd.status_code == 201

    # Summary
    res_sum = client.get("/api/v1/nutrition/daily-summary")
    assert res_sum.status_code == 200
    assert res_sum.json()["calories"]["current"] == 750.0
    assert res_sum.json()["protein"]["current"] == 55.0


def test_athlete_health_and_wearables(client: TestClient, db_session: Session):
    user, profile = _create_authenticated_athlete(db_session, client, "athlete.health@test.com")

    # Recovery
    res_rec = client.post(
        "/api/v1/health/recovery",
        json={
            "recovery_score": 92.0,
            "resting_hr": 52,
            "sleep_quality_pct": 94.0,
        },
    )
    assert res_rec.status_code == 201

    # Latest
    res_latest = client.get("/api/v1/health-metrics/latest")
    assert res_latest.status_code == 200
    assert res_latest.json()["recoveryScore"] == 92.0

    # Wearables
    res_dev = client.get("/api/v1/wearables/devices")
    assert res_dev.status_code == 200
    assert len(res_dev.json()) >= 1


def test_scouting_directory_and_shortlists(client: TestClient, db_session: Session):
    ath_user, ath_prof = _create_authenticated_athlete(db_session, client, "ath.scout@test.com")
    rec_user, rec_prof = _create_authenticated_recruiter(db_session, client, "rec.scout@test.com")

    # Recruiter searches athletes
    res_search = client.get("/api/v1/scouting/athletes?sport=Basketball")
    assert res_search.status_code == 200
    assert res_search.json()["total"] >= 1

    # Create shortlist
    res_sl = client.post(
        "/api/v1/scouting/shortlists",
        json={"name": "Top Prospects 2027", "description": "High school & collegiate recruits"},
    )
    assert res_sl.status_code == 201
    sl_id = res_sl.json()["id"]

    # Add athlete to shortlist
    res_add = client.post(
        f"/api/v1/scouting/shortlists/{sl_id}/athletes",
        json={"athlete_id": str(ath_prof.id), "notes": "Elite court vision"},
    )
    assert res_add.status_code == 201


def test_ai_insights_endpoint(client: TestClient, db_session: Session):
    user, profile = _create_authenticated_athlete(db_session, client, "athlete.ai@test.com")

    res = client.get("/api/v1/ai/insights")
    assert res.status_code == 200
    data = res.json()
    assert "injuryRisk" in data
    assert "readinessScore" in data
    assert len(data["recommendations"]) >= 1
