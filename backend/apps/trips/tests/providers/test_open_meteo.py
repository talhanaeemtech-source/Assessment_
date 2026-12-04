"""Open-Meteo adapter tests (respx-mocked)."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
import respx

from apps.trips.domain.exceptions import (
    ProviderError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
)
from apps.trips.domain.models import Coordinate
from apps.trips.providers.weather.open_meteo_provider import BATCH_SIZE, OpenMeteoProvider

BASE = "https://meteo.test"
URL = f"{BASE}/v1/forecast"
START = datetime(2026, 12, 5, 10, 20, tzinfo=UTC)
END = datetime(2026, 12, 5, 12, 40, tzinfo=UTC)
UNITS = {
    "time": "iso8601",
    "wind_speed_10m": "mp/h",
    "wind_gusts_10m": "mp/h",
    "rain": "inch",
    "showers": "inch",
    "snowfall": "inch",
    "temperature_2m": "°F",
}


def location_payload(hours: int = 4, wind=None, **overrides):
    times = [
        (datetime(2026, 12, 5, 10, tzinfo=UTC) + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M")
        for h in range(hours)
    ]
    hourly = {
        "time": times,
        "wind_speed_10m": wind if wind is not None else [10.0 + h for h in range(hours)],
        "wind_gusts_10m": [20.0] * hours,
        "rain": [0.0] * hours,
        "showers": [0.0] * hours,
        "snowfall": [0.0] * hours,
        "temperature_2m": [30.0] * hours,
    }
    hourly.update(overrides)
    return {"latitude": 40, "longitude": -100, "hourly_units": dict(UNITS), "hourly": hourly}


def locations(n: int):
    return [Coordinate(30 + i * 0.01, -100) for i in range(n)]


def multi(request: httpx.Request) -> httpx.Response:
    count = len(request.url.params["latitude"].split(","))
    body = location_payload() if count == 1 else [location_payload() for _ in range(count)]
    return httpx.Response(200, json=body)


@pytest.fixture
def provider():
    with httpx.Client() as client:
        yield OpenMeteoProvider(base_url=BASE, client=client)


@respx.mock
def test_requests_explicit_units_variables_and_hour_window(provider):
    route = respx.get(URL).mock(side_effect=multi)
    provider.get_hourly(locations(2), START, END)
    params = route.calls[0].request.url.params
    assert params["wind_speed_unit"] == "mph"
    assert params["precipitation_unit"] == "inch"
    assert params["temperature_unit"] == "fahrenheit"
    assert params["timezone"] == "GMT"
    assert set(params["hourly"].split(",")) == {
        "wind_speed_10m",
        "wind_gusts_10m",
        "rain",
        "showers",
        "snowfall",
        "temperature_2m",
    }
    assert params["start_hour"] == "2026-12-05T10:00"  # floored
    assert params["end_hour"] == "2026-12-05T13:00"  # ceiled
    assert params["latitude"] == "30.0000,30.0100"


@respx.mock
def test_batches_locations_and_keeps_alignment(provider):
    route = respx.get(URL).mock(side_effect=multi)
    result = provider.get_hourly(locations(BATCH_SIZE + 50), START, END)
    assert route.call_count == 2
    assert len(route.calls[0].request.url.params["latitude"].split(",")) == BATCH_SIZE
    assert len(route.calls[1].request.url.params["latitude"].split(",")) == 50
    assert len(result.forecasts) == BATCH_SIZE + 50
    assert result.failed_locations == 0
    assert result.warnings == ()


@respx.mock
def test_single_location_object_response_is_normalized(provider):
    respx.get(URL).mock(return_value=httpx.Response(200, json=location_payload()))
    result = provider.get_hourly(locations(1), START, END)
    forecast = result.forecasts[0]
    assert forecast.times[0] == datetime(2026, 12, 5, 10, tzinfo=UTC)
    assert forecast.wind_mph[:2] == (10.0, 11.0)
    assert forecast.temperature_f[0] == 30.0


@respx.mock
def test_null_values_are_preserved_not_zeroed(provider):
    respx.get(URL).mock(
        return_value=httpx.Response(
            200, json=location_payload(wind=[None, 11.0, None, 13.0], snowfall=[None] * 4)
        )
    )
    forecast = provider.get_hourly(locations(1), START, END).forecasts[0]
    assert forecast.wind_mph == (None, 11.0, None, 13.0)
    assert forecast.snowfall_in == (None, None, None, None)


def test_no_locations_makes_no_request(provider):
    with respx.mock(assert_all_called=False) as router:
        route = router.get(URL)
        assert provider.get_hourly([], START, END).forecasts == ()
        assert route.call_count == 0


@respx.mock
@pytest.mark.parametrize(
    "body",
    [
        # unit changed upstream → never silently accept or convert
        {**location_payload(), "hourly_units": {**UNITS, "snowfall": "cm"}},
        # series length differs from time axis
        location_payload(wind=[1.0]),
        # non-numeric value
        location_payload(wind=["calm", 1, 2, 3]),
        # missing variable
        {**location_payload(), "hourly": {"time": []}},
        # wrong location count
        [location_payload(), location_payload()],
    ],
)
def test_malformed_responses_raise(provider, body):
    respx.get(URL).mock(return_value=httpx.Response(200, json=body))
    with pytest.raises(ProviderError):
        provider.get_hourly(locations(1), START, END)


@respx.mock
def test_failed_batch_marks_its_locations_unknown_and_keeps_others(provider):
    calls = {"n": 0}

    def flaky(request):
        calls["n"] += 1
        return multi(request) if calls["n"] == 1 else httpx.Response(500)

    respx.get(URL).mock(side_effect=flaky)
    result = provider.get_hourly(locations(BATCH_SIZE + 10), START, END)
    assert len(result.forecasts) == BATCH_SIZE + 10
    assert result.failed_locations == 10
    assert all(f.times == () for f in result.forecasts[BATCH_SIZE:])
    assert result.forecasts[0].times != ()
    assert "10 of 110" in result.warnings[0]


@respx.mock
def test_all_batches_failing_raises(provider):
    respx.get(URL).mock(return_value=httpx.Response(429))
    with pytest.raises(ProviderRateLimitedError):
        provider.get_hourly(locations(3), START, END)


@respx.mock
def test_timeout_raises_after_retry(provider):
    route = respx.get(URL).mock(side_effect=httpx.ReadTimeout("slow"))
    with pytest.raises(ProviderTimeoutError):
        provider.get_hourly(locations(2), START, END)
    assert route.call_count == 2


@respx.mock
def test_upstream_400_raises_provider_error(provider):
    respx.get(URL).mock(return_value=httpx.Response(400, json={"error": True, "reason": "bad"}))
    with pytest.raises(ProviderError):
        provider.get_hourly(locations(1), START, END)
