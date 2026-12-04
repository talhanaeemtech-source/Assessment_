"""Deterministic route ranking and recommendation (FR-4, RK-1..4).

Eligibility (A-7): a route with any No Travel miles is *ineligible* for a safe
recommendation. No Travel is not a ranking criterion. Eligible routes are ranked by
the brief's exact priority order, using strict lexicographic comparison (A-9):

    1. fewest Severe miles           (RK-1)
    2. fewest High miles             (RK-2)
    3. lowest average risk           (RK-3; a route with no known miles sorts last)
    4. shortest travel time          (RK-4)
    5. provider order                (deterministic final tie-break, not a business rule)

Ineligible routes are listed after every eligible route, in the same order, so the UI
can still show them and their No Travel segments. If no route is eligible, the status
is NO_SAFE_ROUTE and no route is recommended.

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

    @property
    def is_eligible(self) -> bool:
        """A route with No Travel conditions can never be recommended as safe (A-7)."""
        return not self.summary.has_no_travel


@dataclass(frozen=True, slots=True)
class Criterion:
    key: str
    description: str


CRITERIA: tuple[Criterion, ...] = (
    Criterion("severe_miles", "fewest Severe miles"),
    Criterion("high_miles", "fewest High miles"),
    Criterion("average_risk", "lowest average risk"),
    Criterion("duration", "shortest travel time"),
    Criterion("provider_order", "routing provider's preferred order"),
)


def _tenths(miles: float) -> int:
    return round(miles * MILES_RESOLUTION)


def rank_key(c: RouteCandidate) -> tuple[int, int, tuple[int, int], float, int]:
    """Sort key in exactly the brief's priority order (see module docstring)."""
    s = c.summary
    avg = s.average_risk_score
    average_key = (1, 0) if avg is None else (0, round(avg * AVERAGE_RISK_RESOLUTION))
    return (
        _tenths(s.miles(RiskLevel.SEVERE)),
        _tenths(s.miles(RiskLevel.HIGH)),
        average_key,
        c.duration_seconds,
        c.provider_order,
    )


def rank_routes(candidates: Sequence[RouteCandidate]) -> list[RouteCandidate]:
    """Eligible routes in priority order, then ineligible routes in the same order."""
    return sorted(candidates, key=lambda c: (not c.is_eligible, rank_key(c)))


@dataclass(frozen=True, slots=True)
class Recommendation:
    status: RecommendationStatus
    route_id: str | None
    deciding_criterion: str | None
    reason: str
    ranked_route_ids: tuple[str, ...]
    ineligible_route_ids: tuple[str, ...]
    cautions: tuple[str, ...]


def _format_value(criterion: str, c: RouteCandidate) -> str:
    s = c.summary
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


def _no_travel_note(ineligible: Sequence[RouteCandidate]) -> str:
    parts = [
        f"{c.label} ({c.summary.miles(RiskLevel.NO_TRAVEL):.1f} No Travel mi)" for c in ineligible
    ]
    return "Excluded because of No Travel conditions: " + ", ".join(parts) + "."


def recommend(candidates: Sequence[RouteCandidate]) -> Recommendation:
    ranked = rank_routes(candidates)
    ids = tuple(c.route_id for c in ranked)
    eligible = [c for c in ranked if c.is_eligible]
    ineligible = [c for c in ranked if not c.is_eligible]
    ineligible_ids = tuple(c.route_id for c in ineligible)

    if not candidates:
        return Recommendation(
            RecommendationStatus.NO_SAFE_ROUTE, None, None, "No routes were available.", (), (), ()
        )

    if not eligible:
        return Recommendation(
            status=RecommendationStatus.NO_SAFE_ROUTE,
            route_id=None,
            deciding_criterion=None,
            reason=(
                "No safe route is available: every route crosses No Travel conditions. "
                "Consider delaying departure. " + _no_travel_note(ineligible)
            ),
            ranked_route_ids=ids,
            ineligible_route_ids=ineligible_ids,
            cautions=(),
        )

    best = eligible[0]
    s = best.summary
    if len(eligible) == 1:
        criterion_key = None
        reason = (
            f"{best.label} is the only distinct route available for this trip."
            if len(ranked) == 1
            else f"{best.label} is the only route without No Travel conditions."
        )
    else:
        runner_up = eligible[1]
        criterion_key = _deciding_criterion(best, runner_up)
        description = next(c.description for c in CRITERIA if c.key == criterion_key)
        reason = (
            f"{best.label} is recommended: {description} "
            f"({_format_value(criterion_key, best)} vs "
            f"{_format_value(criterion_key, runner_up)} on {runner_up.label})."
        )
    if ineligible:
        reason += " " + _no_travel_note(ineligible)

    cautions: list[str] = []
    if s.miles(RiskLevel.SEVERE) > 0 or s.miles(RiskLevel.HIGH) > 0:
        cautions.append("The route still includes High or Severe risk segments.")
    if s.unknown_miles > 0:
        cautions.append(
            f"Forecast coverage is incomplete: risk is Unknown for {s.unknown_miles:.1f} mi."
        )
    status = (
        RecommendationStatus.RECOMMENDED_WITH_CAUTION
        if cautions
        else RecommendationStatus.RECOMMENDED
    )
    return Recommendation(
        status, best.route_id, criterion_key, reason, ids, ineligible_ids, tuple(cautions)
    )
