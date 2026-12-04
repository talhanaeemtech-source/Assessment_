"""Weather risk classification for one checkpoint (FR-3, RR-*, LR-*).

Missing-data policy (A-6): a missing, non-finite or negative measurement makes that
hazard UNKNOWN. The data is never assumed safe, so incomplete data can never produce an
overall Low: it can only confirm a higher minimum level.
"""

from __future__ import annotations

import math
from collections.abc import Iterable
from dataclasses import dataclass

from apps.trips.domain.enums import Hazard, RiskLevel
from apps.trips.domain.thresholds import (
    LOAD_RULES,
    RAIN_SCALE,
    SNOW_SCALE,
    WIND_SCALE,
    HazardScale,
)

# When two hazards share the highest level, report them in this order (deterministic).
_HAZARD_PRIORITY: tuple[Hazard, ...] = (Hazard.WIND, Hazard.SNOW, Hazard.RAIN)


def _is_valid_measurement(value: float | None) -> bool:
    return value is not None and math.isfinite(value) and value >= 0


def classify(value: float | None, scale: HazardScale) -> RiskLevel:
    if value is None or not _is_valid_measurement(value):
        return RiskLevel.UNKNOWN
    for bound in scale.bounds:
        if bound.contains(value):
            return bound.level
    return scale.above_all


def classify_wind(mph: float | None) -> RiskLevel:
    return classify(mph, WIND_SCALE)


def classify_rain(inches_per_hour: float | None) -> RiskLevel:
    return classify(inches_per_hour, RAIN_SCALE)


def classify_snow(inches_per_hour: float | None) -> RiskLevel:
    return classify(inches_per_hour, SNOW_SCALE)


def max_level(levels: Iterable[RiskLevel]) -> RiskLevel | None:
    """Most severe *known* level, or None if there are no known levels."""
    known = [level for level in levels if level.score is not None]
    if not known:
        return None
    return max(known, key=lambda level: level.score or 0)


def apply_load_rules(wind_level: RiskLevel, load_weight_lb: float) -> tuple[RiskLevel, str | None]:
    """Return the load-adjusted wind level and the ID of the rule that applied, if any."""
    for rule in LOAD_RULES:
        if wind_level == rule.wind_level and load_weight_lb > rule.min_weight_lb_exclusive:
            # Load rules only ever raise a level (A-3).
            escalated = max_level((wind_level, rule.result)) or rule.result
            return escalated, rule.rule_id
    return wind_level, None


@dataclass(frozen=True, slots=True)
class RiskAssessment:
    wind_base: RiskLevel
    """Wind level from the threshold table, before load rules."""
    wind: RiskLevel
    """Wind level after load rules."""
    rain: RiskLevel
    snow: RiskLevel
    overall: RiskLevel
    driving_hazard: Hazard | None
    applied_load_rule: str | None
    data_complete: bool

    @property
    def load_adjusted(self) -> bool:
        return self.applied_load_rule is not None


def assess(
    *,
    wind_mph: float | None,
    rain_in_per_hr: float | None,
    snow_in_per_hr: float | None,
    load_weight_lb: float,
) -> RiskAssessment:
    """Classify one checkpoint's weather, apply load rules and derive the overall level."""
    wind_base = classify_wind(wind_mph)
    wind, rule_id = apply_load_rules(wind_base, load_weight_lb)
    per_hazard = {
        Hazard.WIND: wind,
        Hazard.RAIN: classify_rain(rain_in_per_hr),
        Hazard.SNOW: classify_snow(snow_in_per_hr),
    }
    data_complete = all(level is not RiskLevel.UNKNOWN for level in per_hazard.values())
    worst = max_level(per_hazard.values())

    if worst is None or (not data_complete and worst is RiskLevel.LOW):
        overall = RiskLevel.UNKNOWN
        driving_hazard = None
    else:
        overall = worst
        # A hazard only "drives" the risk when it raises it above Low.
        driving_hazard = (
            None
            if worst is RiskLevel.LOW
            else next(h for h in _HAZARD_PRIORITY if per_hazard[h] is worst)
        )

    return RiskAssessment(
        wind_base=wind_base,
        wind=wind,
        rain=per_hazard[Hazard.RAIN],
        snow=per_hazard[Hazard.SNOW],
        overall=overall,
        driving_hazard=driving_hazard,
        applied_load_rule=rule_id,
        data_complete=data_complete,
    )
