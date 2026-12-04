"""Risk-mile aggregation for one route."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from apps.trips.domain.enums import RiskLevel
from apps.trips.domain.risk import max_level

# Allowed gap between summed segment miles and the route distance. Midpoint attribution
# tiles the route exactly, so any larger gap is a bug.
RECONCILIATION_TOLERANCE_MILES = 0.01


class RiskMilesReconciliationError(AssertionError):
    """Segment miles do not add up to the route distance (internal invariant)."""


@dataclass(frozen=True, slots=True)
class SegmentRisk:
    miles: float
    level: RiskLevel


@dataclass(frozen=True, slots=True)
class RouteRiskSummary:
    miles_by_level: dict[RiskLevel, float]
    total_miles: float
    average_risk_score: float | None
    """Distance-weighted mean of RiskLevel.score over known miles (A-8). None if no known miles."""
    max_level: RiskLevel

    def miles(self, level: RiskLevel) -> float:
        return self.miles_by_level[level]

    @property
    def has_no_travel(self) -> bool:
        return self.miles(RiskLevel.NO_TRAVEL) > 0

    @property
    def unknown_miles(self) -> float:
        return self.miles(RiskLevel.UNKNOWN)


def summarize(segments: Iterable[SegmentRisk], expected_total_miles: float) -> RouteRiskSummary:
    miles_by_level = dict.fromkeys(RiskLevel, 0.0)
    weighted_score = 0.0
    known_miles = 0.0
    seen_levels: list[RiskLevel] = []

    for segment in segments:
        if segment.miles < 0:
            raise ValueError("segment miles must be non-negative")
        miles_by_level[segment.level] += segment.miles
        seen_levels.append(segment.level)
        score = segment.level.score
        if score is not None:
            weighted_score += score * segment.miles
            known_miles += segment.miles

    total = sum(miles_by_level.values())
    if abs(total - expected_total_miles) > RECONCILIATION_TOLERANCE_MILES:
        raise RiskMilesReconciliationError(
            f"segment miles {total:.4f} != route miles {expected_total_miles:.4f}"
        )

    worst = max_level(seen_levels)
    return RouteRiskSummary(
        miles_by_level=miles_by_level,
        total_miles=total,
        average_risk_score=weighted_score / known_miles if known_miles > 0 else None,
        max_level=worst if worst is not None else RiskLevel.UNKNOWN,
    )
