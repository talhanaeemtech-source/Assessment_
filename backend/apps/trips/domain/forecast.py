"""Match an arrival time to the right hourly forecast slot (ARCHITECTURE.md §6).

Open-Meteo hourly semantics:
* precipitation-type variables (rain, showers, snowfall) at time T are the total over
  (T-1h, T]. That total equals the rate in in/hr for that hour. The hour containing
  instant t is therefore the slot ``ceil_hour(t)``.
* instantaneous variables (wind, gust, temperature) at time T are valid at T. The
  closest slot is ``round_hour(t)``.

A missing slot or a null value gives None. A neighbouring hour is never substituted.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

from apps.trips.domain.eta import ensure_aware

ONE_HOUR = timedelta(hours=1)


def floor_hour(t: datetime) -> datetime:
    return t.replace(minute=0, second=0, microsecond=0)


def ceil_hour(t: datetime) -> datetime:
    floored = floor_hour(t)
    return floored if floored == t else floored + ONE_HOUR


def round_hour(t: datetime) -> datetime:
    """Nearest hour; exactly half past rounds up."""
    floored = floor_hour(t)
    return floored + ONE_HOUR if t - floored >= timedelta(minutes=30) else floored


@dataclass(frozen=True, slots=True)
class HourlyForecast:
    """Hourly series for one location. All value tuples align with ``times`` (UTC)."""

    times: tuple[datetime, ...]
    wind_mph: tuple[float | None, ...]
    gust_mph: tuple[float | None, ...]
    rain_in: tuple[float | None, ...]
    showers_in: tuple[float | None, ...]
    snowfall_in: tuple[float | None, ...]
    temperature_f: tuple[float | None, ...]
    _index: dict[datetime, int] = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        n = len(self.times)
        series: Sequence[tuple[float | None, ...]] = (
            self.wind_mph,
            self.gust_mph,
            self.rain_in,
            self.showers_in,
            self.snowfall_in,
            self.temperature_f,
        )
        if any(len(values) != n for values in series):
            raise ValueError("all hourly series must have the same length as times")
        index = {ensure_aware(t).astimezone(UTC): i for i, t in enumerate(self.times)}
        object.__setattr__(self, "_index", index)

    def slot(self, t: datetime) -> int | None:
        return self._index.get(t.astimezone(UTC))

    @classmethod
    def empty(cls) -> HourlyForecast:
        return cls((), (), (), (), (), (), ())


@dataclass(frozen=True, slots=True)
class WeatherSample:
    """Weather matched to one instant. Values are None when unavailable."""

    requested_time: datetime
    instant_slot_time: datetime
    accumulation_slot_time: datetime
    wind_mph: float | None
    gust_mph: float | None
    rain_in_per_hr: float | None
    snow_in_per_hr: float | None
    temperature_f: float | None

    @property
    def is_complete(self) -> bool:
        return None not in (self.wind_mph, self.rain_in_per_hr, self.snow_in_per_hr)


def _value_at(values: tuple[float | None, ...], index: int | None) -> float | None:
    return None if index is None else values[index]


def _sum_or_none(*values: float | None) -> float | None:
    if any(v is None for v in values):
        return None
    return sum(v for v in values if v is not None)


def sample_at(forecast: HourlyForecast, t: datetime) -> WeatherSample:
    t_utc = ensure_aware(t).astimezone(UTC)
    instant_time = round_hour(t_utc)
    accumulation_time = ceil_hour(t_utc)
    i_instant = forecast.slot(instant_time)
    i_accum = forecast.slot(accumulation_time)
    return WeatherSample(
        requested_time=t_utc,
        instant_slot_time=instant_time,
        accumulation_slot_time=accumulation_time,
        wind_mph=_value_at(forecast.wind_mph, i_instant),
        gust_mph=_value_at(forecast.gust_mph, i_instant),
        # Liquid rain rate = large-scale rain + convective showers (A-13).
        rain_in_per_hr=_sum_or_none(
            _value_at(forecast.rain_in, i_accum), _value_at(forecast.showers_in, i_accum)
        ),
        snow_in_per_hr=_value_at(forecast.snowfall_in, i_accum),
        temperature_f=_value_at(forecast.temperature_f, i_instant),
    )
