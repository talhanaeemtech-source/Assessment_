"""Immutable domain value objects. Provider response formats never appear here."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from apps.trips.domain.exceptions import TripAnalysisError


class InvalidCoordinateError(TripAnalysisError, ValueError):
    code = "invalid_coordinate"
    default_message = "A coordinate is outside the valid latitude/longitude range."


@dataclass(frozen=True, slots=True)
class Coordinate:
    lat: float
    lon: float

    def __post_init__(self) -> None:
        if not (math.isfinite(self.lat) and math.isfinite(self.lon)):
            raise InvalidCoordinateError(details={"lat": self.lat, "lon": self.lon})
        if not (-90.0 <= self.lat <= 90.0 and -180.0 <= self.lon <= 180.0):
            raise InvalidCoordinateError(details={"lat": self.lat, "lon": self.lon})


@dataclass(frozen=True, slots=True)
class Route:
    """A normalized route as returned by a routing provider."""

    id: str
    geometry: tuple[Coordinate, ...]
    distance_miles: float
    duration_seconds: float
    provider: str
    source: str
    """How the provider produced it, e.g. 'primary', 'native_alternative'."""
    warnings: tuple[str, ...] = field(default_factory=tuple)
