"""Every numeric business rule from the assessment brief, in one place.

Source: docs/assessment-brief.pdf, "Risk Rules" and "Load rules".
Boundary interpretation: docs/ASSESSMENT_REQUIREMENTS.md, A-1 and A-3.

Each hazard scale is a list of upper bounds checked in order. A value belongs to the
first band whose bound it is below (or equal to, when ``inclusive`` is set). A value
above every bound is No Travel.
"""

from __future__ import annotations

from dataclasses import dataclass

from apps.trips.domain.enums import RiskLevel


@dataclass(frozen=True, slots=True)
class UpperBound:
    level: RiskLevel
    value: float
    inclusive: bool = False

    def contains(self, measurement: float) -> bool:
        return measurement < self.value or (self.inclusive and measurement == self.value)


@dataclass(frozen=True, slots=True)
class HazardScale:
    name: str
    unit: str
    bounds: tuple[UpperBound, ...]
    above_all: RiskLevel = RiskLevel.NO_TRAVEL


# Wind (mph): <25 | 25–34 | 35–44 | 45–54 | ≥55. Integer bands widened to cover
# continuous values: 34.6 mph is Moderate, 55.0 mph is No Travel.
WIND_SCALE = HazardScale(
    name="wind",
    unit="mph",
    bounds=(
        UpperBound(RiskLevel.LOW, 25.0),
        UpperBound(RiskLevel.MODERATE, 35.0),
        UpperBound(RiskLevel.HIGH, 45.0),
        UpperBound(RiskLevel.SEVERE, 55.0),
    ),
)

# Rain (in/hr): <0.10 | 0.10–0.25 | 0.25–0.50 | 0.50–1.00 | >1.00.
# Shared edges go to the more severe band; the brief's explicit ">1.00" keeps 1.00 Severe.
RAIN_SCALE = HazardScale(
    name="rain",
    unit="in/hr",
    bounds=(
        UpperBound(RiskLevel.LOW, 0.10),
        UpperBound(RiskLevel.MODERATE, 0.25),
        UpperBound(RiskLevel.HIGH, 0.50),
        UpperBound(RiskLevel.SEVERE, 1.00, inclusive=True),
    ),
)

# Snow (in/hr): <0.5 | 0.5–1.0 | 1.0–2.0 | 2.0–3.0 | >3.0.
SNOW_SCALE = HazardScale(
    name="snow",
    unit="in/hr",
    bounds=(
        UpperBound(RiskLevel.LOW, 0.5),
        UpperBound(RiskLevel.MODERATE, 1.0),
        UpperBound(RiskLevel.HIGH, 2.0),
        UpperBound(RiskLevel.SEVERE, 3.0, inclusive=True),
    ),
)


@dataclass(frozen=True, slots=True)
class LoadRule:
    """If the *wind* band equals ``wind_level`` and the load is strictly heavier than
    ``min_weight_lb_exclusive``, the wind risk becomes ``result`` (never lowered)."""

    rule_id: str
    wind_level: RiskLevel
    min_weight_lb_exclusive: float
    result: RiskLevel


# LR-1 "≥55 mph → No Travel for any load" is already the wind scale's top band, so it
# applies with no weight condition. It is tested explicitly in test_risk.py.
LOAD_RULES: tuple[LoadRule, ...] = (
    LoadRule("LR-2", RiskLevel.SEVERE, 30_000.0, RiskLevel.NO_TRAVEL),  # 45–54 mph + >30,000 lb
    LoadRule("LR-3", RiskLevel.HIGH, 40_000.0, RiskLevel.SEVERE),  # 35–44 mph + >40,000 lb
)

# Input bounds (engineering decisions, A-4 / A-2; not from the brief).
MAX_LOAD_WEIGHT_LB = 200_000.0
CHECKPOINT_INTERVALS_MILES: tuple[int, ...] = (10, 25, 50)
DEFAULT_CHECKPOINT_INTERVAL_MILES = 25

# Heatmap slider range from the brief: 0–48 hours.
FORECAST_SLIDER_HOURS = 48
