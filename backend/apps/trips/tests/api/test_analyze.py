"""POST /api/v1/trips/analyze/ and GET /api/v1/geocoding/search/ (providers faked)."""

from datetime import UTC, datetime, timedelta

import pytest
from rest_framework.test import APIClient

from apps.trips.domain.enums import RouteSource
from apps.trips.domain.exceptions import (
    NoRouteFoundError,
    ProviderConfigurationError,
    ProviderError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
)
from apps.trips.domain.models import Coordinate
from apps.trips.providers.geocoding.base import Place
from apps.trips.services import factory
from apps.trips.services.analysis_service import TripAnalysisService
from apps.trips.tests.fakes import (
    DESTINATION,
    ORIGIN,
    THREE_ROUTES,
    FakeRouting,
    FakeWeather,
    make_route,
)

URL = "/api/v1/trips/analyze/"


def departure(hours_from_now: float = 2) -> str:
    t = datetime.now(UTC) + timedelta(hours=hours_from_now)
    return t.astimezone().isoformat()  # local offset, explicit


def payload(**overrides):
    body = {
        "origin": {"lat": ORIGIN.lat, "lon": ORIGIN.lon, "label": "Origin, NE"},
        "destination": {"lat": DESTINATION.lat, "lon": DESTINATION.lon, "label": "Dest, IA"},
        "departure_time": departure(),
        "load_weight_lb": 35000,
        "checkpoint_interval_miles": 25,
    }
    body.update(overrides)
    return body


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def providers(monkeypatch):
    """Wire the real service with fake providers; tests mutate these fakes."""
    routing, weather = FakeRouting(), FakeWeather()
    state = {"max_locations": 400}

    def build():
        return TripAnalysisService(
            routing=routing, weather=weather, max_weather_locations=state["max_locations"]
        )

    monkeypatch.setattr(factory, "get_analysis_service", build)
    return routing, weather, state


def post(client, body):
    return client.post(URL, body, format="json")


# --- success -----------------------------------------------------------------------


def test_successful_analysis_contract(client, providers):
    _, weather, _ = providers
    response = post(client, payload())

    assert response.status_code == 200, response.json()
    data = response.json()
    assert data["api_version"] == "v1"
    assert data["request_id"] == response["X-Request-ID"]
    assert data["status"] == "complete"
    assert data["routing"] == {"strategy": "via_points", "route_count": 3}
    assert data["input"]["checkpoint_interval_miles"] == 25
    assert data["input"]["departure_time"].endswith("Z")
    assert data["forecast"]["slider_hours"] == 48
    assert data["recommendation"]["status"] == "recommended"
    assert data["recommendation"]["route_id"] == "route-1"  # all calm → shortest time
    assert data["recommendation"]["deciding_criterion"] == "duration"
    assert [r["rank"] for r in data["routes"]] == [1, 2, 3]
    assert len(weather.calls) == 1  # one batched fetch per analysis

    route = data["routes"][0]
    assert route["source"] == "primary"
    assert route["is_eligible"] is True
    assert len(route["geometry"]) >= 2
    cps = route["checkpoints"]
    assert cps[0]["is_origin"] and cps[-1]["is_destination"]
    assert cps[0]["distance_miles"] == 0
    assert [c["distance_miles"] for c in cps[1:4]] == [25.0, 50.0, 75.0]
    assert sum(c["segment_miles"] for c in cps) == pytest.approx(route["distance_miles"], abs=0.05)
    etas = [datetime.fromisoformat(c["eta"]) for c in cps]
    assert etas == sorted(etas)
    assert etas[-1] - etas[0] == timedelta(hours=5)
    assert cps[1]["weather"] == {
        "wind_mph": 5.0,
        "gust_mph": 5.0,
        "rain_in_per_hr": 0.0,
        "snow_in_per_hr": 0.0,
        "temperature_f": 40.0,
    }
    assert cps[1]["risk"]["overall"] == "low"
    assert cps[1]["risk"]["driving_hazard"] is None
    assert "." not in cps[1]["eta"]  # whole seconds
    assert cps[1]["risk"]["data_complete"] is True
    assert route["summary"]["miles_by_level"]["low"] == pytest.approx(
        route["distance_miles"], abs=0.05
    )
    assert route["summary"]["unknown_miles"] == 0

    heatmap = data["heatmap"]
    assert heatmap["level_codes"] == ["low", "moderate", "high", "severe", "no_travel"]
    assert heatmap["points"]
    assert all(len(p["levels"]) == 49 for p in heatmap["points"])
    assert heatmap["points"][0]["levels"][0] == 0
    assert data["warnings"] == []


def test_severe_weather_on_one_corridor_changes_recommendation(client, providers):
    _, weather, _ = providers
    # Severe wind (45-54 mph) only north of 40.5°N: route-2 bulges north.
    weather.fn = lambda c, t: (50.0, 0.0, 0.0) if c.lat > 40.5 else (5.0, 0.0, 0.0)
    data = post(client, payload(load_weight_lb=10_000)).json()
    by_id = {r["id"]: r for r in data["routes"]}
    assert by_id["route-2"]["summary"]["miles_by_level"]["severe"] > 0
    assert data["recommendation"]["route_id"] == "route-1"
    assert data["routes"][-1]["id"] == "route-2"


def test_load_rule_escalates_wind_and_is_reported(client, providers):
    _, weather, _ = providers
    weather.fn = lambda c, t: (40.0, 0.0, 0.0)  # High wind band
    data = post(client, payload(load_weight_lb=45_000)).json()
    risk = data["routes"][0]["checkpoints"][1]["risk"]
    assert risk["wind_before_load_rules"] == "high"
    assert risk["wind"] == "severe"
    assert risk["load_rule_applied"] == "LR-3"
    assert data["recommendation"]["status"] == "recommended_with_caution"


def test_no_travel_everywhere_reports_no_safe_route_but_keeps_details(client, providers):
    _, weather, _ = providers
    weather.fn = lambda c, t: (60.0, 0.0, 0.0)
    data = post(client, payload()).json()
    rec = data["recommendation"]
    assert rec["status"] == "no_safe_route"
    assert rec["route_id"] is None
    assert set(rec["ineligible_route_ids"]) == {"route-1", "route-2", "route-3"}
    for route in data["routes"]:
        assert route["is_eligible"] is False
        assert route["summary"]["has_no_travel"] is True
        assert route["checkpoints"][1]["risk"]["overall"] == "no_travel"


def test_no_travel_route_is_ineligible_and_others_ranked(client, providers):
    _, weather, _ = providers
    weather.fn = lambda c, t: (60.0, 0.0, 0.0) if c.lat > 40.5 else (5.0, 0.0, 0.0)
    data = post(client, payload()).json()
    assert data["recommendation"]["ineligible_route_ids"] == ["route-2"]
    assert data["recommendation"]["route_id"] == "route-1"
    assert data["routes"][-1]["id"] == "route-2"
    assert data["routes"][-1]["is_eligible"] is False


@pytest.mark.parametrize("count", [1, 2])
def test_one_or_two_routes_are_reported_honestly(client, providers, count):
    routing, _, _ = providers
    routing.routes = THREE_ROUTES[:count]
    routing.warnings = (f"Only {count} distinct route(s) could be found for this trip.",)
    data = post(client, payload()).json()
    assert data["routing"]["route_count"] == count
    assert len(data["routes"]) == count
    assert routing.warnings[0] in data["warnings"]
    if count == 1:
        assert "only distinct route" in data["recommendation"]["reason"]


# --- partial weather -----------------------------------------------------------------


def test_partial_weather_failure_is_unknown_and_flagged(client, providers):
    _, weather, _ = providers
    weather.fail_locations = lambda c: c.lon > -97.0  # eastern part of the trip
    data = post(client, payload()).json()
    assert data["status"] == "partial"
    route = data["routes"][0]
    assert route["summary"]["unknown_miles"] > 0
    assert route["summary"]["incomplete_checkpoint_count"] > 0
    unknown_cp = next(c for c in route["checkpoints"] if c["position"][1] > -97.0)
    assert unknown_cp["risk"]["overall"] == "unknown"
    assert unknown_cp["weather"]["wind_mph"] is None  # not zero
    assert data["recommendation"]["status"] == "recommended_with_caution"
    assert any("incomplete" in c for c in data["recommendation"]["cautions"])
    assert any("could not be retrieved" in w for w in data["warnings"])
    assert any("shown as Unknown, not Low" in w for w in data["warnings"])
    assert any(level is None for p in data["heatmap"]["points"] for level in p["levels"])


def test_forecast_horizon_shorter_than_trip_marks_late_checkpoints_unknown(client, providers):
    _, weather, _ = providers
    weather.hours_available = 4  # window starts 1 h before departure → ~3 h of trip covered
    data = post(client, payload(departure_time=departure(0.5))).json()
    cps = data["routes"][0]["checkpoints"]
    assert cps[0]["risk"]["overall"] == "low"
    assert cps[-1]["risk"]["overall"] == "unknown"
    assert data["status"] == "partial"


def test_too_many_weather_locations_is_rejected_clearly(client, providers):
    *_, state = providers
    state["max_locations"] = 5
    response = post(client, payload(checkpoint_interval_miles=10))
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "analysis_too_large"


# --- provider failures ---------------------------------------------------------------


@pytest.mark.parametrize(
    ("error", "status", "code"),
    [
        (ProviderTimeoutError("openrouteservice"), 504, "provider_timeout"),
        (ProviderRateLimitedError("openrouteservice"), 503, "provider_rate_limited"),
        (ProviderConfigurationError("openrouteservice"), 503, "provider_not_configured"),
        (ProviderError("openrouteservice"), 502, "provider_error"),
        (NoRouteFoundError(), 422, "no_route_found"),
    ],
)
def test_routing_failures_map_to_safe_errors(client, providers, error, status, code):
    routing, _, _ = providers
    routing.error = error
    response = post(client, payload())
    assert response.status_code == status
    body = response.json()
    assert body["error"]["code"] == code
    assert body["request_id"] == response["X-Request-ID"]


def test_weather_total_failure_maps_to_error(client, providers):
    _, weather, _ = providers
    weather.error = ProviderRateLimitedError("open-meteo")
    response = post(client, payload())
    assert response.status_code == 503
    assert response.json()["error"]["details"]["provider"] == "open-meteo"


def test_unexpected_exception_returns_generic_500_without_internals(client, providers):
    routing, _, _ = providers
    routing.error = RuntimeError("database password is hunter2")
    response = post(client, payload())
    assert response.status_code == 500
    assert response.json()["error"] == {
        "code": "internal_error",
        "message": "An unexpected error occurred.",
        "details": {},
    }
    assert "hunter2" not in response.content.decode()


# --- validation ------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"origin": {"lat": 95, "lon": -100, "label": "x"}}, "origin"),
        ({"destination": {"lat": 40, "lon": -181, "label": "x"}}, "destination"),
        ({"origin": {"lat": 40, "lon": -100}}, "origin"),
        ({"origin": {"lat": 40, "lon": -100, "label": "x" * 201}}, "origin"),
        ({"departure_time": "2026-12-06T08:00:00"}, "departure_time"),  # no timezone
        ({"departure_time": "next tuesday"}, "departure_time"),
        ({"departure_time": "2020-01-01T08:00:00Z"}, "departure_time"),  # past
        ({"departure_time": departure(24 * 8)}, "departure_time"),  # > 7 days
        ({"load_weight_lb": 0}, "load_weight_lb"),
        ({"load_weight_lb": -5}, "load_weight_lb"),
        ({"load_weight_lb": 250_000}, "load_weight_lb"),
        ({"load_weight_lb": "heavy"}, "load_weight_lb"),
        ({"checkpoint_interval_miles": 30}, "checkpoint_interval_miles"),
        ({"destination": {"lat": ORIGIN.lat, "lon": ORIGIN.lon, "label": "same"}}, "destination"),
    ],
)
def test_invalid_inputs_return_field_errors(client, providers, overrides, field):
    routing, _, _ = providers
    response = post(client, payload(**overrides))
    assert response.status_code == 400
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert field in body["error"]["details"]["fields"]
    assert routing.calls == []  # providers never called with invalid input


def test_missing_required_fields(client, providers):
    response = post(client, {})
    fields = response.json()["error"]["details"]["fields"]
    assert response.status_code == 400
    assert {"origin", "destination", "departure_time", "load_weight_lb"} <= set(fields)


def test_interval_defaults_to_25(client, providers):
    body = payload()
    del body["checkpoint_interval_miles"]
    assert post(client, body).json()["input"]["checkpoint_interval_miles"] == 25


def test_utc_z_suffix_accepted(client, providers):
    t = (datetime.now(UTC) + timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    assert post(client, payload(departure_time=t)).status_code == 200


def test_malformed_json_body(client, providers):
    response = client.post(URL, "{not json", content_type="application/json")
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "parse_error"


def test_get_not_allowed(client, providers):
    assert client.get(URL).status_code == 405


# --- geocoding -----------------------------------------------------------------------------


class FakeGeocoder:
    def __init__(self, error=None):
        self.error = error
        self.queries = []

    def search(self, text, limit):
        self.queries.append((text, limit))
        if self.error:
            raise self.error
        return [Place("Chicago, IL, USA", Coordinate(41.88, -87.63))]


def test_geocoding_search(client, monkeypatch):
    geocoder = FakeGeocoder()
    monkeypatch.setattr(factory, "get_geocoding_provider", lambda: geocoder)
    response = client.get("/api/v1/geocoding/search/", {"q": "  Chicago "})
    assert response.status_code == 200
    assert response.json() == {
        "results": [{"label": "Chicago, IL, USA", "lat": 41.88, "lon": -87.63}]
    }
    assert geocoder.queries == [("Chicago", 5)]


@pytest.mark.parametrize("params", [{}, {"q": "a"}, {"q": "x" * 201}])
def test_geocoding_validation(client, monkeypatch, params):
    geocoder = FakeGeocoder()
    monkeypatch.setattr(factory, "get_geocoding_provider", lambda: geocoder)
    response = client.get("/api/v1/geocoding/search/", params)
    assert response.status_code == 400
    assert geocoder.queries == []


def test_geocoding_provider_failure(client, monkeypatch):
    monkeypatch.setattr(
        factory, "get_geocoding_provider", lambda: FakeGeocoder(ProviderTimeoutError("geo"))
    )
    response = client.get("/api/v1/geocoding/search/", {"q": "Chicago"})
    assert response.status_code == 504
    assert response.json()["error"]["code"] == "provider_timeout"


def test_route_source_labels_survive_serialization(client, providers):
    routing, _, _ = providers
    routing.routes = (make_route(1), make_route(2, 1.0, 5.5, RouteSource.NATIVE_ALTERNATIVE))
    sources = [r["source"] for r in post(client, payload()).json()["routes"]]
    assert sorted(sources) == ["native_alternative", "primary"]
