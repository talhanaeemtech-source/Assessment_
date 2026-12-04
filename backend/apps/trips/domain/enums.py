"""Enumerations shared across the domain."""

from __future__ import annotations

from enum import StrEnum


class RiskLevel(StrEnum):
    """Risk levels from the assessment table, plus UNKNOWN for missing data.

    UNKNOWN has no severity score: it is never "safe" and never compared numerically.
    """

    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    SEVERE = "severe"
    NO_TRAVEL = "no_travel"
    UNKNOWN = "unknown"

    @property
    def score(self) -> int | None:
        """Ordinal score used for 'average risk' (A-8). None for UNKNOWN."""
        return _SCORES.get(self)

    @property
    def label(self) -> str:
        return _LABELS[self]


_SCORES: dict[RiskLevel, int] = {
    RiskLevel.LOW: 0,
    RiskLevel.MODERATE: 1,
    RiskLevel.HIGH: 2,
    RiskLevel.SEVERE: 3,
    RiskLevel.NO_TRAVEL: 4,
}

_LABELS: dict[RiskLevel, str] = {
    RiskLevel.LOW: "Low",
    RiskLevel.MODERATE: "Moderate",
    RiskLevel.HIGH: "High",
    RiskLevel.SEVERE: "Severe",
    RiskLevel.NO_TRAVEL: "No Travel",
    RiskLevel.UNKNOWN: "Unknown",
}

KNOWN_LEVELS: tuple[RiskLevel, ...] = tuple(_SCORES)


class Hazard(StrEnum):
    WIND = "wind"
    RAIN = "rain"
    SNOW = "snow"


class RecommendationStatus(StrEnum):
    RECOMMENDED = "recommended"
    RECOMMENDED_WITH_CAUTION = "recommended_with_caution"
    NO_SAFE_ROUTE = "no_safe_route"


class RouteSource(StrEnum):
    """How the routing provider produced a route (kept visible in the UI, A-16)."""

    PRIMARY = "primary"
    NATIVE_ALTERNATIVE = "native_alternative"
    VIA_POINT_ALTERNATIVE = "via_point_alternative"
