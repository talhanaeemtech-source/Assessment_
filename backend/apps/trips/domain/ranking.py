"""Deterministic route ranking and recommendation (FR-4, RK-1..4).

The ranking is a strict lexicographic comparison in the brief's priority order. There is
no weighted score (A-9). Tier 0, "fewest No Travel miles", is our interpretation A-7 / OD-2.

    0. fewest No Travel miles        (A-7)
    1. fewest Severe miles           (RK-1)
    2. fewest High miles             (RK-2)
    3. lowest average risk           (RK-3; a route with no known miles sorts last)
    4. shortest travel time          (RK-4)
    5. provider order                (deterministic final tie-break)

Miles are compared in whole tenths of a mile and average risk in thousandths, so
floating-point noise cannot decide a recommendation.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from apps.trips.domain.enums import RecommendationStatus, RiskLevel
from apps.trips.domain.summary import RouteRiskSummary

MILES_RESOLUTION = 10  # compare in 0.1 mi
AVERAGE_RISK_RESOLUTION = 1000  # compare in 0.001


@dataclass(frozen=True, slots=True)
class RouteCandidate:
    route_id: str
    label: str
    provider_order: int
    duration_seconds: float
    summary: RouteRiskSummary


@dataclass(frozen=True, slots=True)
class Criterion:
    key: str
    description: str


CRITERIA: tuple[Criterion, ...] = (
    Criterion("no_travel_miles", "fewest No Travel miles"),
    Criterion("severe_miles", "fewest Severe miles"),
    Criterion("high_miles", "fewest High miles"),
    Criterion("average_risk", "lowest average risk"),
    Criterion("duration", "shortest travel time"),
    Criterion("provider_order", "routing provider's preferred order"),
)


def _tenths(miles: float) -> int:
    return round(miles * MILES_RESOLUTION)


def rank_key(c: RouteCandidate) -> tuple[int, int, int, tuple[int, int], float, int]:
    s = c.summary
    avg = s.average_risk_score
    average_key = (1, 0) if avg is None else (0, round(avg * AVERAGE_RISK_RESOLUTION))
    return (
        _tenths(s.miles(RiskLevel.NO_TRAVEL)),
        _tenths(s.miles(RiskLevel.SEVERE)),
        _tenths(s.miles(RiskLevel.HIGH)),
        average_key,
        c.duration_seconds,
        c.provider_order,
    )


def rank_routes(candidates: Sequence[RouteCandidate]) -> list[RouteCandidate]:
    return sorted(candidates, key=rank_key)


@dataclass(frozen=True, slots=True)
class Recommendation:
    status: RecommendationStatus
    route_id: str | None
    deciding_criterion: str | None
    reason: str
    ranked_route_ids: tuple[str, ...]


def _format_value(criterion: str, c: RouteCandidate) -> str:
    s = c.summary
    if criterion == "no_travel_miles":
        return f"{s.miles(RiskLevel.NO_TRAVEL):.1f} mi"
    if criterion == "severe_miles":
        return f"{s.miles(RiskLevel.SEVERE):.1f} mi"
    if criterion == "high_miles":
        return f"{s.miles(RiskLevel.HIGH):.1f} mi"
    if criterion == "average_risk":
        avg = s.average_risk_score
        return "unknown" if avg is None else f"{avg:.2f}"
    if criterion == "duration":
        return f"{c.duration_seconds / 3600:.1f} h"
    return f"#{c.provider_order + 1}"


def _deciding_criterion(best: RouteCandidate, runner_up: RouteCandidate) -> str:
    for criterion, a, b in zip(CRITERIA, rank_key(best), rank_key(runner_up), strict=True):
        if a != b:
            return criterion.key
    return CRITERIA[-1].key  # pragma: no cover - provider_order is unique


def recommend(candidates: Sequence[RouteCandidate]) -> Recommendation:
    if not candidates:
        return Recommendation(
            RecommendationStatus.NO_SAFE_ROUTE, None, None, "No routes were available.", ()
        )
    ranked = rank_routes(candidates)
    best = ranked[0]
    s = best.summary
    ids = tuple(c.route_id for c in ranked)

    if s.has_no_travel:
        # Tier 0 sorts No Travel routes last, so the best route having No Travel miles
        # means every route does. Nothing is presented as safe.
        return Recommendation(
            status=RecommendationStatus.NO_SAFE_ROUTE,
            route_id=None,
            deciding_criterion=None,
            reason=(
                "Every available route crosses No Travel conditions. Delay departure or "
                f"choose another time. {best.label} has the least exposure "
                f"({s.miles(RiskLevel.NO_TRAVEL):.1f} No Travel mi)."
            ),
            ranked_route_ids=ids,
        )

    if len(ranked) == 1:
        criterion_key = None
        reason = f"{best.label} is the only route the routing provider returned."
    else:
        runner_up = ranked[1]
        criterion_key = _deciding_criterion(best, runner_up)
        description = next(c.description for c in CRITERIA if c.key == criterion_key)
        reason = (
            f"{best.label} is recommended: {description} "
            f"({_format_value(criterion_key, best)} vs "
            f"{_format_value(criterion_key, runner_up)} on {runner_up.label})."
        )

    cautions: list[str] = []
    if s.miles(RiskLevel.SEVERE) > 0 or s.miles(RiskLevel.HIGH) > 0:
        cautions.append("it still includes High or Severe risk segments")
    if s.unknown_miles > 0:
        cautions.append(f"weather data is unavailable for {s.unknown_miles:.1f} mi")
    status = (
        RecommendationStatus.RECOMMENDED_WITH_CAUTION
        if cautions
        else RecommendationStatus.RECOMMENDED
    )
    if cautions:
        reason += " Use caution: " + "; ".join(cautions) + "."

    return Recommendation(status, best.route_id, criterion_key, reason, ids)
