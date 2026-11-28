"""
Pydantic schemas for ML data ingestion, validation, and normalization.
Enforces strict type coercion, plausible biological bounds, and timestamp validation.
"""

from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, Field, field_validator, model_validator


METRIC_BOUNDS = {
    "SPRINT_40YD": (4.00, 10.00),
    "SPRINT_100M": (9.50, 25.00),
    "SPRINT_60M": (6.00, 15.00),
    "SPRINT_VELOCITY_MAX": (5.00, 13.00),
    "VERTICAL_JUMP": (25.0, 130.0),
    "BROAD_JUMP": (120.0, 380.0),
    "AGILITY_SHUTTLE_5_10_5": (3.60, 7.50),
    "AGILITY_L_DRILL": (6.20, 11.00),
    "VO2_MAX": (25.0, 95.0),
    "BENCH_PRESS_1RM": (30.0, 320.0),
    "BENCH_PRESS_225_REPS": (0, 55),
    "ACWR_7_28": (0.20, 3.00),
}


class RawPerformanceRecord(BaseModel):
    """Raw record as parsed from source CSV/JSON."""
    athlete_uuid: str = Field(..., min_length=3, max_length=100)
    sport: str = Field(..., min_length=2, max_length=50)
    position: str = Field(..., min_length=1, max_length=50)
    gender: Literal["M", "F", "Other"] = "M"
    age: float = Field(..., ge=14.0, le=55.0)
    height_cm: float = Field(..., ge=120.0, le=250.0)
    weight_kg: float = Field(..., ge=40.0, le=220.0)
    metric_code: str = Field(..., min_length=2, max_length=50)
    metric_value: float
    unit: str = Field(..., min_length=1, max_length=20)
    trial_sequence: int = Field(..., ge=1)
    test_date: datetime
    days_rest: Optional[int] = Field(default=3, ge=0, le=120)
    source: str = Field(default="open_benchmark_dataset_v1")

    @field_validator("metric_code")
    @classmethod
    def validate_metric_code(cls, v: str) -> str:
        clean = v.strip().upper()
        if clean not in METRIC_BOUNDS:
            raise ValueError(f"Unsupported or unstandardized metric_code: {clean}")
        return clean

    @model_validator(mode="after")
    def validate_metric_bounds(self):
        code = self.metric_code
        val = self.metric_value
        if code in METRIC_BOUNDS:
            low, high = METRIC_BOUNDS[code]
            if not (low <= val <= high):
                raise ValueError(
                    f"Metric value {val} for {code} is outside physiological bounds [{low}, {high}]"
                )
        return self


class LongitudinalTrialRecord(BaseModel):
    """Normalized longitudinal record ready for feature engineering."""
    athlete_uuid: str
    sport: str
    position: str
    gender: str
    age: float
    height_cm: float
    weight_kg: float
    bmi: float
    metric_code: str
    trial_sequence: int
    test_date: datetime
    days_since_first_trial: float
    days_since_prior_trial: float
    prior_metric_value: Optional[float]
    historical_mean_metric: Optional[float]
    historical_best_metric: Optional[float]
    days_rest: int
    target_metric_value: float
    source: str
