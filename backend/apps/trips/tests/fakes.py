"""In-memory provider fakes for service and API tests (no HTTP)."""

from __future__ import annotations

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from apps.trips.domain.enums import RouteSource
from apps.trips.domain.forecast import HourlyForecast, ceil_hour, floor_hour
from apps.trips.domain.geo import cumulative_miles
from apps.trips.domain.models import Coordinate, Route
from apps.trips.providers.routing.base import RouteSet
from apps.trips.providers.weather.base import WeatherBatch

ORIGIN = Coordinate(40.0, -100.0)
DESTINATION = Coordinate(40.0, -95.0)  # ~265 mi east


def make_route(
    index: int,
    bulge_deg: float = 0.0,
    hours: float = 5.0,
    source: RouteSource = RouteSource.PRIMARY,
    n: int = 200,
) -> Route:
    geometry = tuple(
        Coordinate(
            ORIGIN.lat + (DESTINATION.lat - ORIGIN.lat) * t + bulge_deg * math.sin(math.pi * t),
            ORIGIN.lon + (DESTINATION.lon - ORIGIN.lon) * t,
        )
        for t in (i / (n - 1) for i in range(n))
    )
    return Route(
        id=f"route-{index}",
        geometry=geometry,
        distance_miles=cumulative_miles(geometry)[-1],
        duration_seconds=hours * 3600,
        provider="fake",
        source=source,
    )


THREE_ROUTES = (
    make_route(1, 0.0, 5.0),
    make_route(2, 1.0, 5.5, RouteSource.VIA_POINT_ALTERNATIVE),
    make_route(3, -1.0, 5.4, RouteSource.VIA_POINT_ALTERNATIVE),
)


@dataclass
class FakeRouting:
    routes: tuple[Route, ...] = THREE_ROUTES
    warnings: tuple[str, ...] = ()
    error: Exception | None = None
    calls: list[tuple[Coordinate, Coordinate]] = field(default_factory=list)

    def get_routes(self, origin: Coordinate, destination: Coordinate) -> RouteSet:
        self.calls.append((origin, destination))
        if self.error:
            raise self.error
        return RouteSet(self.routes, "via_points", self.warnings)


# (coordinate, time) -> (wind_mph, rain_in_per_hr, snow_in_per_hr) or None for missing
WeatherFn = Callable[[Coordinate, datetime], tuple[float, float, float] | None]


def calm(_: Coordinate, __: datetime) -> tuple[float, float, float]:
    return (5.0, 0.0, 0.0)


@dataclass
class FakeWeather:
    fn: WeatherFn = calm
    error: Exception | None = None
    hours_available: int | None = None
    """If set, the forecast stops this many hours after the window start (horizon)."""
    fail_locations: Callable[[Coordinate], bool] | None = None
    calls: list[tuple[list[Coordinate], datetime, datetime]] = field(default_factory=list)

    def get_hourly(
        self, locations: Sequence[Coordinate], start: datetime, end: datetime
    ) -> WeatherBatch:
        self.calls.append((list(locations), start, end))
        if self.error:
            raise self.error
        first = floor_hour(start.astimezone(UTC))
        last = ceil_hour(end.astimezone(UTC))
        count = int((last - first) / timedelta(hours=1)) + 1
        if self.hours_available is not None:
            count = min(count, self.hours_available)
        times = tuple(first + timedelta(hours=h) for h in range(count))
        forecasts, failed = [], 0
        for loc in locations:
            if self.fail_locations and self.fail_locations(loc):
                forecasts.append(HourlyForecast.empty())
                failed += 1
                continue
            values = [self.fn(loc, t) for t in times]
            wind = tuple(None if v is None else v[0] for v in values)
            rain = tuple(None if v is None else v[1] for v in values)
            snow = tuple(None if v is None else v[2] for v in values)
            zeros = tuple(None if v is None else 0.0 for v in values)
            forecasts.append(
                HourlyForecast(times, wind, wind, rain, zeros, snow, tuple(40.0 for _ in times))
            )
        warnings = (
            (
                f"Weather data could not be retrieved for {failed} of {len(locations)} "
                "sample locations; their risk is shown as Unknown.",
            )
            if failed
            else ()
        )
        return WeatherBatch(tuple(forecasts), failed, warnings)
