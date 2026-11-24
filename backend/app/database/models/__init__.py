"""
Athlete Management Platform - Database Models Index
Exports all SQLAlchemy models for clean imports and Alembic autogenerate discovery.
"""

from backend.app.database.base import Base
from backend.app.database.models.user import User
from backend.app.database.models.role import Role, UserRole
from backend.app.database.models.session import RefreshSession
from backend.app.database.models.audit import AuditLog
from backend.app.database.models.athlete import AthleteProfile
from backend.app.database.models.recruiter import RecruiterProfile
from backend.app.database.models.organization import Organization, OrganizationMembership
from backend.app.database.models.sport import (
    Sport,
    SportPosition,
    Team,
    AthleteSportProfile,
    AthleteMeasurement,
    AthleteGoal,
)
from backend.app.database.models.performance import (
    PerformanceTest,
    PerformanceRecord,
    PerformanceBenchmark,
)
from backend.app.database.models.training import (
    ExerciseCatalog,
    TrainingPlan,
    TrainingPlanDay,
    TrainingSession,
    TrainingExercise,
)
from backend.app.database.models.nutrition import (
    FoodCatalog,
    NutritionMeal,
    HydrationLog,
    NutritionGoal,
)
from backend.app.database.models.health import (
    HealthMetricType,
    HealthMetricRecord,
    WearableDevice,
    WearableConnection,
    RecoveryRecord,
    InjuryRecord,
)
from backend.app.database.models.scouting import (
    ScoutingShortlist,
    ScoutingShortlistItem,
    AthleteRecruiterAccess,
    RecruitmentInquiry,
)
from backend.app.database.models.contract import Contract, ContractEvent
from backend.app.database.models.notification import (
    Notification,
    NotificationPreference,
    CommunityPost,
    CommunityComment,
)
from backend.app.database.models.ai import (
    MLModel,
    MLModelVersion,
    MLPrediction,
    MLRecommendation,
)

__all__ = [
    "Base",
    "User",
    "Role",
    "UserRole",
    "RefreshSession",
    "AuditLog",
    "AthleteProfile",
    "RecruiterProfile",
    "Organization",
    "OrganizationMembership",
    "Sport",
    "SportPosition",
    "Team",
    "AthleteSportProfile",
    "AthleteMeasurement",
    "AthleteGoal",
    "PerformanceTest",
    "PerformanceRecord",
    "PerformanceBenchmark",
    "ExerciseCatalog",
    "TrainingPlan",
    "TrainingPlanDay",
    "TrainingSession",
    "TrainingExercise",
    "FoodCatalog",
    "NutritionMeal",
    "HydrationLog",
    "NutritionGoal",
    "HealthMetricType",
    "HealthMetricRecord",
    "WearableDevice",
    "WearableConnection",
    "RecoveryRecord",
    "InjuryRecord",
    "ScoutingShortlist",
    "ScoutingShortlistItem",
    "AthleteRecruiterAccess",
    "RecruitmentInquiry",
    "Contract",
    "ContractEvent",
    "Notification",
    "NotificationPreference",
    "CommunityPost",
    "CommunityComment",
    "MLModel",
    "MLModelVersion",
    "MLPrediction",
    "MLRecommendation",
]
