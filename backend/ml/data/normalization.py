"""
Normalization utilities for athletic data ingestion.
Handles unit conversions, alias mapping, and physical derivations.
"""

from datetime import datetime, timezone
from typing import Dict, Any, Tuple


CODE_ALIASES = {
    "40YD": "SPRINT_40YD",
    "40-YARD DASH": "SPRINT_40YD",
    "40 YARD DASH": "SPRINT_40YD",
    "SPRINT 40M": "SPRINT_40YD",
    "40YD_DASH": "SPRINT_40YD",
    "VERTICAL JUMP": "VERTICAL_JUMP",
    "VERT JUMP": "VERTICAL_JUMP",
    "VJ": "VERTICAL_JUMP",
    "CMJ": "VERTICAL_JUMP",
    "BROAD JUMP": "BROAD_JUMP",
    "BJ": "BROAD_JUMP",
    "PRO AGILITY": "AGILITY_SHUTTLE_5_10_5",
    "20YD SHUTTLE": "AGILITY_SHUTTLE_5_10_5",
    "SHUTTLE": "AGILITY_SHUTTLE_5_10_5",
    "3-CONE": "AGILITY_L_DRILL",
    "3 CONE": "AGILITY_L_DRILL",
    "L-DRILL": "AGILITY_L_DRILL",
    "VO2 MAX": "VO2_MAX",
    "VO2MAX": "VO2_MAX",
    "BENCH PRESS": "BENCH_PRESS_1RM",
    "BENCH": "BENCH_PRESS_1RM",
}


def normalize_metric_code(raw_code_or_name: str) -> str:
    """Map external or informal name to canonical platform metric code."""
    clean = raw_code_or_name.strip().upper()
    return CODE_ALIASES.get(clean, clean)


def convert_unit(value: float, from_unit: str, target_metric_code: str) -> Tuple[float, str]:
    """Convert input value to canonical platform unit."""
    u = from_unit.strip().lower()
    
    # Distance / Height
    if u in ["in", "inch", "inches"]:
        return round(value * 2.54, 2), "cm"
    if u in ["ft", "feet"]:
        return round(value * 30.48, 2), "cm"
    if u in ["m", "meter", "meters"] and target_metric_code in ["VERTICAL_JUMP", "BROAD_JUMP"]:
        return round(value * 100.0, 2), "cm"
    
    # Weight / Mass
    if u in ["lb", "lbs", "pound", "pounds"]:
        return round(value * 0.45359237, 2), "kg"
        
    # Speed
    if u in ["mph"]:
        return round(value * 1.60934, 2), "km/h"
    if u in ["m/s"] and target_metric_code == "TENNIS_SERVE_SPEED":
        return round(value * 3.6, 2), "km/h"

    # Default: already in canonical unit
    return round(value, 2), from_unit


def calculate_bmi(height_cm: float, weight_kg: float) -> float:
    """Calculate Body Mass Index (BMI)."""
    if height_cm <= 0:
        return 0.0
    height_m = height_cm / 100.0
    return round(weight_kg / (height_m * height_m), 2)


def parse_utc_timestamp(val: Any) -> datetime:
    """Parse various datetime inputs into timezone-aware UTC datetime."""
    if isinstance(val, datetime):
        if val.tzinfo is None:
            return val.replace(tzinfo=timezone.utc)
        return val.astimezone(timezone.utc)
    if isinstance(val, str):
        # Handle ISO format or common date strings
        try:
            dt = datetime.fromisoformat(val)
            if dt.tzinfo is None:
                return dt.replace(tzinfo=timezone.utc)
            return dt.astimezone(timezone.utc)
        except Exception:
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%m/%d/%Y"]:
                try:
                    dt = datetime.strptime(val, fmt)
                    return dt.replace(tzinfo=timezone.utc)
                except ValueError:
                    pass
    raise ValueError(f"Cannot parse timestamp: {val}")
