"""Analysis pipeline behaviour that the API tests do not pin down precisely."""

import dataclasses
from datetime import UTC, datetime, timedelta

import pytest

from apps.trips.domain.enums import RiskLevel
from apps.trips.domain.geo import haversine_miles, simplify
from apps.trips.domain.models import Coordinate
from apps.trips.services.analysis_service import AnalysisStatus, TripAnalysisService, TripRequest
from apps.trips.services.corridor_service import build_corridor, thin_evenly
from apps.trips.tests.fakes import DESTINATION, ORIGIN, FakeRouting, FakeWeather, make_route

DEPARTURE = datetime(2026, 12, 6, 14, 10, tzinfo=UTC)


BASE_REQUEST = TripRequest(
    origin=ORIGIN,
    origin_label="A",
    destination=DESTINATION,
    destination_label="B",
    departure=DEPARTURE,
    load_weight_lb=20_000.0,
    interval_miles=25,
)


def request(**overrides):
    return dataclasses.replace(BASE_REQUEST, **overrides)


def service(routing=None, weather=None, **kwargs):
    return TripAnalysisService(
        routing=routing or FakeRouting(routes=(make_route(1),)),
        weather=weather or FakeWeather(),
        **kwargs,
    )


def test_checkpoint_weather_is_matched_at_eta_not_departure():
    # Severe wind only between 16:00 and 17:00 UTC. The trip runs 14:10–19:10 (5 h), so only
    # checkpoints whose ETA falls in that hour may be Severe.
    def fn(_c, t):
        return (50.0, 0.0, 0.0) if t.hour == 16 else (5.0, 0.0, 0.0)

    analysis = service(weather=FakeWeather(fn=fn)).analyze(request())
    for cp in analysis.routes[0].checkpoints:
        nearest_hour = cp.weather.instant_slot_time.hour
        expected = RiskLevel.SEVERE if nearest_hour == 16 else RiskLevel.LOW
        assert cp.risk.overall is expected, (cp.eta, cp.risk.overall)
    levels = {cp.risk.overall for cp in analysis.routes[0].checkpoints}
    assert levels == {RiskLevel.LOW, RiskLevel.SEVERE}


def test_weather_window_covers_trip_and_48h_slider_with_one_fetch():
    weather = FakeWeather()
    service(weather=weather).analyze(request())
    assert len(weather.calls) == 1
    _, start, end = weather.calls[0]
    assert start == DEPARTURE - timedelta(hours=1)
    assert end == DEPARTURE + timedelta(hours=48) + timedelta(hours=1)


def test_long_trip_extends_window_past_slider():
    routing = FakeRouting(routes=(make_route(1, hours=60),))
    weather = FakeWeather()
    service(routing, weather).analyze(request())
    _, _, end = weather.calls[0]
    assert end == DEPARTURE + timedelta(hours=61)


def test_weather_locations_are_deduplicated_across_routes():
    weather = FakeWeather()
    routing = FakeRouting(routes=(make_route(1), make_route(2)))  # identical geometry
    analysis = service(routing, weather).analyze(request())
    locations = weather.calls[0][0]
    assert len(locations) == len(set(locations))
    assert len(analysis.routes) == 2


def test_heatmap_frames_follow_departure_plus_h():
    # Forecast slots are hourly; the weather turns at 00:00, the slot nearest frame 10 (00:10).
    turn = DEPARTURE.replace(minute=0) + timedelta(hours=10)

    def fn(_c, t):
        return (60.0, 0.0, 0.0) if t >= turn else (5.0, 0.0, 0.0)

    analysis = service(weather=FakeWeather(fn=fn)).analyze(request())
    assert analysis.heatmap_start == DEPARTURE
    levels = analysis.heatmap_points[0].levels
    assert len(levels) == 49
    assert levels[0] is RiskLevel.LOW
    assert levels[9] is RiskLevel.LOW
    assert levels[10] is RiskLevel.NO_TRAVEL
    assert levels[48] is RiskLevel.NO_TRAVEL


def test_heatmap_applies_load_rules():
    weather = FakeWeather(fn=lambda c, t: (40.0, 0.0, 0.0))
    heavy = service(weather=weather).analyze(request(load_weight_lb=45_000))
    light = service(weather=weather).analyze(request(load_weight_lb=10_000))
    assert heavy.heatmap_points[0].levels[0] is RiskLevel.SEVERE
    assert light.heatmap_points[0].levels[0] is RiskLevel.HIGH


def test_corridor_is_thinned_to_fit_location_budget_with_warning():
    weather = FakeWeather()
    analysis = service(weather=weather, max_weather_locations=20).analyze(request())
    assert len(weather.calls[0][0]) <= 20
    assert any("heatmap was sampled more sparsely" in w for w in analysis.warnings)
    assert analysis.status is AnalysisStatus.COMPLETE


def test_risk_miles_reconcile_with_route_distance():
    analysis = service().analyze(request(interval_miles=10))
    route = analysis.routes[0]
    assert sum(route.summary.miles_by_level.values()) == pytest.approx(route.route.distance_miles)


def test_corridor_points_include_lateral_offsets():
    route = make_route(1)
    corridor = build_corridor([route.geometry])
    off_route = [p for p in corridor if abs(p.lat - 40.0) > 0.2]
    assert off_route
    assert max(haversine_miles(p, Coordinate(40.0, p.lon)) for p in corridor) == pytest.approx(
        20, abs=5
    )


def test_thin_evenly():
    points = [Coordinate(0, i * 0.1) for i in range(10)]
    assert thin_evenly(points, 20) == points
    assert len(thin_evenly(points, 3)) == 3
    assert thin_evenly(points, 0) == []


def test_simplify_keeps_endpoints_and_removes_collinear_points():
    line = [Coordinate(40, -100 + i * 0.01) for i in range(100)]
    simplified = simplify(line, 0.0005)
    assert simplified == [line[0], line[-1]]
    corner = [Coordinate(40, -100), Coordinate(40, -99), Coordinate(41, -99)]
    assert simplify(corner, 0.0005) == corner
