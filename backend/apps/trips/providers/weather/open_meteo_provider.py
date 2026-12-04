"""Open-Meteo hourly forecast adapter (multi-location, bounded batches).

Units are requested explicitly (mph, inch, °F, GMT) and checked against
``hourly_units`` in the response. A unit mismatch is a provider error, never a silent
conversion. Null values are kept as None.
"""

from __future__ import annotations

import logging
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import httpx

from apps.trips.domain.exceptions import ProviderError
from apps.trips.domain.forecast import HourlyForecast, ceil_hour, floor_hour
from apps.trips.domain.models import Coordinate
from apps.trips.providers.http import UpstreamHTTPError, send_json
from apps.trips.providers.weather.base import WeatherBatch

logger = logging.getLogger(__name__)

PROVIDER = "open-meteo"
BATCH_SIZE = 100  # locations per request; keeps URLs well under common length limits

# Open-Meteo variable → (HourlyForecast field, expected unit string)
VARIABLES: dict[str, tuple[str, str]] = {
    "wind_speed_10m": ("wind_mph", "mp/h"),
    "wind_gusts_10m": ("gust_mph", "mp/h"),
    "rain": ("rain_in", "inch"),
    "showers": ("showers_in", "inch"),
    "snowfall": ("snowfall_in", "inch"),
    "temperature_2m": ("temperature_f", "°F"),
}
TIME_FORMAT = "%Y-%m-%dT%H:%M"


def _coord(value: float) -> str:
    return f"{value:.4f}"


def _optional_float(value: Any) -> float | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int | float):
        raise TypeError("non-numeric weather value")
    return float(value)


class OpenMeteoProvider:
    def __init__(self, *, base_url: str, client: httpx.Client) -> None:
        self._url = f"{base_url.rstrip('/')}/v1/forecast"
        self._client = client

    def get_hourly(
        self, locations: Sequence[Coordinate], start: datetime, end: datetime
    ) -> WeatherBatch:
        if not locations:
            return WeatherBatch(forecasts=())
        start_utc = floor_hour(start.astimezone(UTC))
        end_utc = ceil_hour(end.astimezone(UTC))

        forecasts: list[HourlyForecast] = []
        failed = 0
        last_error: ProviderError | None = None
        for offset in range(0, len(locations), BATCH_SIZE):
            batch = locations[offset : offset + BATCH_SIZE]
            try:
                forecasts.extend(self._fetch_batch(batch, start_utc, end_utc))
            except ProviderError as exc:
                # Keep successful batches; mark this batch Unknown rather than failing
                # the whole analysis. If every batch fails, raise below.
                logger.warning("weather batch failed (%d locations): %s", len(batch), exc.code)
                last_error = exc
                failed += len(batch)
                forecasts.extend(HourlyForecast.empty() for _ in batch)

        if failed == len(locations) and last_error is not None:
            raise last_error
        warnings = (
            (
                f"Weather data could not be retrieved for {failed} of {len(locations)} sample "
                "locations; their risk is shown as Unknown.",
            )
            if failed
            else ()
        )
        return WeatherBatch(forecasts=tuple(forecasts), failed_locations=failed, warnings=warnings)

    def _fetch_batch(
        self, batch: Sequence[Coordinate], start: datetime, end: datetime
    ) -> list[HourlyForecast]:
        params = {
            "latitude": ",".join(_coord(c.lat) for c in batch),
            "longitude": ",".join(_coord(c.lon) for c in batch),
            "hourly": ",".join(VARIABLES),
            "wind_speed_unit": "mph",
            "precipitation_unit": "inch",
            "temperature_unit": "fahrenheit",
            "timezone": "GMT",
            "start_hour": start.strftime(TIME_FORMAT),
            "end_hour": end.strftime(TIME_FORMAT),
        }
        try:
            payload = send_json(PROVIDER, lambda: self._client.get(self._url, params=params))
        except UpstreamHTTPError as exc:
            reason = exc.payload.get("reason") if isinstance(exc.payload, dict) else None
            logger.warning("open-meteo rejected request: %s", reason)
            raise ProviderError(PROVIDER, details={"status": exc.status_code}) from exc

        # A single location returns an object; several locations return a list.
        items = payload if isinstance(payload, list) else [payload]
        if len(items) != len(batch):
            raise ProviderError(
                PROVIDER,
                details={
                    "reason": "location_count_mismatch",
                    "expected": len(batch),
                    "received": len(items),
                },
            )
        return [self._parse_location(item) for item in items]

    @staticmethod
    def _parse_location(item: Any) -> HourlyForecast:
        try:
            units = item["hourly_units"]
            hourly = item["hourly"]
            for variable, (_, expected_unit) in VARIABLES.items():
                if units[variable] != expected_unit:
                    raise ProviderError(
                        PROVIDER,
                        details={
                            "reason": "unexpected_unit",
                            "variable": variable,
                            "unit": units[variable],
                        },
                    )
            times = tuple(
                datetime.strptime(t, TIME_FORMAT).replace(tzinfo=UTC) for t in hourly["time"]
            )
            series = {
                field: tuple(_optional_float(v) for v in hourly[variable])
                for variable, (field, _) in VARIABLES.items()
            }
            return HourlyForecast(times=times, **series)
        except ProviderError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            # Includes series whose length differs from `time` (HourlyForecast validates).
            raise ProviderError(PROVIDER, details={"reason": "malformed_location"}) from exc
