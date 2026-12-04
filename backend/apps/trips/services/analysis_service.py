"""Trip analysis orchestration (application layer).

Pipeline: routes → checkpoints + ETAs → corridor points → one batched weather fetch →
forecast matching → risk → risk miles → ranking → recommendation. Providers are
injected as protocols. All business rules live in ``apps.trips.domain``.
"""

from __future__ import annotations

import logging
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

from apps.trips.domain.checkpoints import CheckpointLocation, generate_checkpoints
from apps.trips.domain.enums import RiskLevel
from apps.trips.domain.eta import ensure_aware, proportional_eta
from apps.trips.domain.exceptions import AnalysisTooLargeError
from apps.trips.domain.forecast import HourlyForecast, WeatherSample, sample_at
from apps.trips.domain.models import Coordinate, Route
from apps.trips.domain.ranking import Recommendation, RouteCandidate, recommend
from apps.trips.domain.risk import RiskAssessment, assess
from apps.trips.domain.summary import RouteRiskSummary, SegmentRisk, summarize
from apps.trips.domain.thresholds import FORECAST_SLIDER_HOURS
from apps.trips.providers.routing.base import RoutingProvider
from apps.trips.providers.weather.base import WeatherProvider
from apps.trips.services.corridor_service import build_corridor, snap, thin_evenly

logger = logging.getLogger(__name__)

# Weather locations are snapped to ~0.05° (≈3.5 mi), at or below forecast-model grid
# spacing, so nearby checkpoints share one request slot.
WEATHER_GRID_DEGREES = 0.05
MAX_WEATHER_LOCATIONS = 400
FORECAST_PADDING = timedelta(hours=1)


class AnalysisStatus(StrEnum):
    COMPLETE = "complete"
    PARTIAL = "partial"  # some weather data is missing; affected risk is Unknown


@dataclass(frozen=True, slots=True)
class TripRequest:
    origin: Coordinate
    origin_label: str
    destination: Coordinate
    destination_label: str
    departure: datetime
    load_weight_lb: float
    interval_miles: int


@dataclass(frozen=True, slots=True)
class CheckpointResult:
    location: CheckpointLocation
    eta: datetime
    weather: WeatherSample
    risk: RiskAssessment


@dataclass(frozen=True, slots=True)
class RouteAnalysis:
    route: Route
    label: str
    provider_order: int
    checkpoints: tuple[CheckpointResult, ...]
    summary: RouteRiskSummary
    rank: int
    is_eligible: bool


@dataclass(frozen=True, slots=True)
class HeatmapPoint:
    coordinate: Coordinate
    levels: tuple[RiskLevel, ...]
    """Overall risk at departure + h hours, for h = 0..FORECAST_SLIDER_HOURS."""


@dataclass(frozen=True, slots=True)
class TripAnalysis:
    request: TripRequest
    status: AnalysisStatus
    routing_strategy: str
    routes: tuple[RouteAnalysis, ...]
    recommendation: Recommendation
    heatmap_start: datetime
    heatmap_points: tuple[HeatmapPoint, ...]
    forecast_window_start: datetime
    forecast_window_end: datetime
    warnings: tuple[str, ...]


class TripAnalysisService:
    def __init__(
        self,
        *,
        routing: RoutingProvider,
        weather: WeatherProvider,
        max_weather_locations: int = MAX_WEATHER_LOCATIONS,
    ) -> None:
        self._routing = routing
        self._weather = weather
        self._max_locations = max_weather_locations

    def analyze(self, request: TripRequest) -> TripAnalysis:
        departure = ensure_aware(request.departure).astimezone(UTC)
        route_set = self._routing.get_routes(request.origin, request.destination)
        warnings: list[str] = list(route_set.warnings)

        # 1. Checkpoints and proportional ETAs, on full-resolution geometry.
        planned: list[tuple[Route, list[tuple[CheckpointLocation, datetime]]]] = []
        for route in route_set.routes:
            locations = generate_checkpoints(
                route.geometry, request.interval_miles, route.distance_miles
            )
            planned.append(
                (
                    route,
                    [
                        (
                            cp,
                            proportional_eta(
                                departure,
                                route.duration_seconds,
                                cp.distance_miles,
                                route.distance_miles,
                            ),
                        )
                        for cp in locations
                    ],
                )
            )

        # 2. Unique weather locations: checkpoints first (required), then the corridor
        #    (optional, thinned to fit the budget).
        checkpoint_keys = _unique(
            snap(cp.coordinate, WEATHER_GRID_DEGREES) for _, cps in planned for cp, _ in cps
        )
        if len(checkpoint_keys) > self._max_locations:
            raise AnalysisTooLargeError(
                details={
                    "weather_locations": len(checkpoint_keys),
                    "limit": self._max_locations,
                    "interval_miles": request.interval_miles,
                }
            )
        corridor = build_corridor(r.geometry for r in route_set.routes)
        budget = self._max_locations - len(checkpoint_keys)
        if len(corridor) > budget:
            corridor = thin_evenly(corridor, budget)
            warnings.append("The weather heatmap was sampled more sparsely to stay within limits.")
        corridor_keys = [snap(c, WEATHER_GRID_DEGREES) for c in corridor]
        all_keys = _unique([*checkpoint_keys, *corridor_keys])

        # 3. One batched forecast fetch covering every ETA and the 0–48 h slider.
        last_eta = max((eta for _, cps in planned for _, eta in cps), default=departure)
        slider_end = departure + timedelta(hours=FORECAST_SLIDER_HOURS)
        window_start = departure - FORECAST_PADDING
        window_end = max(last_eta, slider_end) + FORECAST_PADDING
        batch = self._weather.get_hourly(all_keys, window_start, window_end)
        warnings.extend(batch.warnings)
        forecast_by_key: dict[Coordinate, HourlyForecast] = dict(
            zip(all_keys, batch.forecasts, strict=True)
        )

        def forecast_for(point: Coordinate) -> HourlyForecast:
            return forecast_by_key.get(snap(point, WEATHER_GRID_DEGREES), HourlyForecast.empty())

        # 4. Per-checkpoint matching and risk; per-route summaries.
        candidates: list[RouteCandidate] = []
        analyzed: list[tuple[Route, str, int, tuple[CheckpointResult, ...], RouteRiskSummary]] = []
        for order, (route, cps) in enumerate(planned):
            label = f"Route {order + 1}"
            results = tuple(
                _assess_checkpoint(cp, eta, forecast_for(cp.coordinate), request.load_weight_lb)
                for cp, eta in cps
            )
            summary = summarize(
                (SegmentRisk(r.location.segment_miles, r.risk.overall) for r in results),
                expected_total_miles=route.distance_miles,
            )
            analyzed.append((route, label, order, results, summary))
            candidates.append(
                RouteCandidate(route.id, label, order, route.duration_seconds, summary)
            )

        recommendation = recommend(candidates)
        rank_of = {route_id: i + 1 for i, route_id in enumerate(recommendation.ranked_route_ids)}
        ineligible = set(recommendation.ineligible_route_ids)
        routes = tuple(
            RouteAnalysis(
                route, label, order, results, summary, rank_of[route.id], route.id not in ineligible
            )
            for route, label, order, results, summary in analyzed
        )

        incomplete = [
            (ra.label, r) for ra in routes for r in ra.checkpoints if not r.risk.data_complete
        ]
        if incomplete:
            affected = sorted({label for label, _ in incomplete})
            warnings.append(
                f"Forecast data is missing for {len(incomplete)} checkpoint(s) on "
                f"{', '.join(affected)}; their risk is shown as Unknown, not Low."
            )
        status = (
            AnalysisStatus.PARTIAL
            if incomplete or batch.failed_locations
            else AnalysisStatus.COMPLETE
        )

        # 5. Heatmap frames: risk at departure + h for every corridor point.
        frame_times = [departure + timedelta(hours=h) for h in range(FORECAST_SLIDER_HOURS + 1)]
        heatmap = tuple(
            HeatmapPoint(
                point,
                tuple(
                    _assess_sample(
                        sample_at(forecast_for(point), t), request.load_weight_lb
                    ).overall
                    for t in frame_times
                ),
            )
            for point in corridor
        )

        return TripAnalysis(
            request=request,
            status=status,
            routing_strategy=route_set.strategy,
            routes=routes,
            recommendation=recommendation,
            heatmap_start=departure,
            heatmap_points=heatmap,
            forecast_window_start=window_start,
            forecast_window_end=window_end,
            warnings=tuple(warnings),
        )


def _unique(points: Iterable[Coordinate]) -> list[Coordinate]:
    seen: set[Coordinate] = set()
    ordered: list[Coordinate] = []
    for p in points:
        if p not in seen:
            seen.add(p)
            ordered.append(p)
    return ordered


def _assess_sample(sample: WeatherSample, load_weight_lb: float) -> RiskAssessment:
    return assess(
        wind_mph=sample.wind_mph,
        rain_in_per_hr=sample.rain_in_per_hr,
        snow_in_per_hr=sample.snow_in_per_hr,
        load_weight_lb=load_weight_lb,
    )


def _assess_checkpoint(
    location: CheckpointLocation, eta: datetime, forecast: HourlyForecast, load_weight_lb: float
) -> CheckpointResult:
    sample = sample_at(forecast, eta)
    return CheckpointResult(location, eta, sample, _assess_sample(sample, load_weight_lb))
