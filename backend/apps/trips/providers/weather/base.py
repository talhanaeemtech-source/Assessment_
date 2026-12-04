"""Weather provider contract."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from apps.trips.domain.forecast import HourlyForecast
from apps.trips.domain.models import Coordinate


@dataclass(frozen=True, slots=True)
class WeatherBatch:
    forecasts: tuple[HourlyForecast, ...]
    """Aligned with the requested locations. Empty forecasts mark locations whose data
    could not be retrieved; they produce Unknown risk and are never treated as safe."""
    failed_locations: int = 0
    warnings: tuple[str, ...] = field(default_factory=tuple)


class WeatherProvider(Protocol):
    def get_hourly(
        self, locations: Sequence[Coordinate], start: datetime, end: datetime
    ) -> WeatherBatch: ...
