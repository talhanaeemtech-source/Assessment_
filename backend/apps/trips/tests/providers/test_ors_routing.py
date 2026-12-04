"""ORS adapter tests. All HTTP is mocked with respx; no real network access."""

import json
import math

import httpx
import pytest
import respx

from apps.trips.domain.enums import RouteSource
from apps.trips.domain.exceptions import (
    NoRouteFoundError,
    ProviderConfigurationError,
    ProviderError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
)
from apps.trips.domain.models import Coordinate
from apps.trips.providers.routing.ors_provider import OrsRoutingProvider

BASE = "https://ors.test"
URL = f"{BASE}/openrouteservice/v2/directions/driving-hgv/geojson"
KEY = "secret-test-key"
CHICAGO = Coordinate(41.8781, -87.6298)
DENVER = Coordinate(39.7392, -104.9903)
NEAR_CHICAGO = Coordinate(41.95, -87.80)  # ~10 mi away: native alternatives apply
MI = 1609.344


def geometry(a: Coordinate, b: Coordinate, bulge_deg: float = 0.0, n: int = 60):
    """[lon, lat] polyline from a to b, bowed north by bulge_deg at the midpoint."""
    return [
        [
            a.lon + (b.lon - a.lon) * t,
            a.lat + (b.lat - a.lat) * t + bulge_deg * math.sin(math.pi * t),
        ]
        for t in (i / (n - 1) for i in range(n))
    ]


def feature(coords, miles: float, hours: float, warnings=None):
    props = {"summary": {"distance": miles * MI, "duration": hours * 3600}}
    if warnings:
        props["warnings"] = warnings
    return {
        "type": "Feature",
        "geometry": {"type": "LineString", "coordinates": coords},
        "properties": props,
    }


def ok(*features):
    return httpx.Response(200, json={"type": "FeatureCollection", "features": list(features)})


def ors_error(status: int, code: int):
    return httpx.Response(status, json={"error": {"code": code, "message": "ors says no"}})


@pytest.fixture
def provider():
    with httpx.Client() as client:
        yield OrsRoutingProvider(api_key=KEY, base_url=BASE, client=client)


PRIMARY = feature(geometry(CHICAGO, DENVER), 1000, 15, warnings=[{"code": 1, "message": "Toll"}])
NORTH = feature(geometry(CHICAGO, DENVER, bulge_deg=1.5), 1100, 17)
SOUTH = feature(geometry(CHICAGO, DENVER, bulge_deg=-1.5), 1080, 16)


@respx.mock
def test_long_trip_uses_primary_plus_left_and_right_via_routes(provider):
    route = respx.post(URL).mock(side_effect=[ok(PRIMARY), ok(NORTH), ok(SOUTH)])

    result = provider.get_routes(CHICAGO, DENVER)

    assert result.strategy == "via_points"
    assert [r.id for r in result.routes] == ["route-1", "route-2", "route-3"]
    assert [r.source for r in result.routes] == [
        RouteSource.PRIMARY,
        RouteSource.VIA_POINT_ALTERNATIVE,
        RouteSource.VIA_POINT_ALTERNATIVE,
    ]
    assert result.routes[0].distance_miles == pytest.approx(1000)
    assert result.routes[0].duration_seconds == pytest.approx(15 * 3600)
    assert result.routes[0].warnings == ("Toll",)
    assert result.routes[0].geometry[0] == Coordinate(CHICAGO.lat, CHICAGO.lon)
    assert result.warnings == ()

    assert route.call_count == 3
    primary_body = json.loads(route.calls[0].request.content)
    assert primary_body["coordinates"] == [[CHICAGO.lon, CHICAGO.lat], [DENVER.lon, DENVER.lat]]
    assert "alternative_routes" not in primary_body
    for call in route.calls[1:]:
        body = json.loads(call.request.content)
        assert len(body["coordinates"]) == 3
        assert "continue_straight" not in body  # disables ORS fast routing (34 s vs 0.4 s)
    # The two via points lie on opposite sides of the route (Chicago→Denver runs east-west).
    lat_left = json.loads(route.calls[1].request.content)["coordinates"][1][1]
    lat_right = json.loads(route.calls[2].request.content)["coordinates"][1][1]
    mid = (CHICAGO.lat + DENVER.lat) / 2
    assert (lat_left - mid) * (lat_right - mid) < 0


@respx.mock
def test_api_key_sent_in_header_not_url(provider):
    route = respx.post(URL).mock(side_effect=[ok(PRIMARY), ok(NORTH), ok(SOUTH)])
    provider.get_routes(CHICAGO, DENVER)
    request = route.calls[0].request
    assert request.headers["Authorization"] == KEY
    assert "application/geo+json" in request.headers["Accept"]
    assert KEY not in str(request.url)


@respx.mock
def test_duplicate_via_routes_are_rejected_and_count_is_honest(provider):
    respx.post(URL).mock(side_effect=[ok(PRIMARY), ok(PRIMARY), ok(NORTH)])
    result = provider.get_routes(CHICAGO, DENVER)
    assert len(result.routes) == 2
    assert "The left-side alternative duplicated an existing route." in result.warnings
    assert (
        "Only 2 distinct routes could be found for this trip (up to 3 are requested)."
        in result.warnings
    )


@respx.mock
def test_via_route_duplicating_the_other_via_route_is_rejected(provider):
    respx.post(URL).mock(side_effect=[ok(PRIMARY), ok(NORTH), ok(NORTH)])
    result = provider.get_routes(CHICAGO, DENVER)
    assert len(result.routes) == 2


@respx.mock
def test_failed_via_requests_do_not_fail_the_analysis(provider):
    respx.post(URL).mock(
        side_effect=[
            ok(PRIMARY),
            httpx.Response(500),  # left: non-retryable 5xx
            httpx.ReadTimeout("slow"),
            httpx.ReadTimeout("slow"),  # right: timeout after retry
        ]
    )
    result = provider.get_routes(CHICAGO, DENVER)
    assert [r.source for r in result.routes] == [RouteSource.PRIMARY]
    assert "The left-side alternative could not be routed." in result.warnings
    assert "The right-side alternative could not be routed." in result.warnings
    assert (
        "Only 1 distinct route could be found for this trip (up to 3 are requested)."
        in result.warnings
    )


@respx.mock
def test_unroutable_via_point_is_retried_closer_to_the_route(provider):
    route = respx.post(URL).mock(
        side_effect=[ok(PRIMARY), ors_error(404, 2010), ok(NORTH), ok(SOUTH)]
    )
    result = provider.get_routes(CHICAGO, DENVER)
    assert len(result.routes) == 3
    assert route.call_count == 4
    first, retry = (json.loads(c.request.content)["coordinates"][1] for c in route.calls[1:3])
    mid = [(CHICAGO.lon + DENVER.lon) / 2, (CHICAGO.lat + DENVER.lat) / 2]
    # The retry via point is closer to the route than the first attempt.
    assert abs(retry[1] - mid[1]) < abs(first[1] - mid[1])


@respx.mock
def test_side_skipped_when_retry_is_also_unroutable(provider):
    route = respx.post(URL).mock(
        side_effect=[ok(PRIMARY), ors_error(404, 2010), ors_error(404, 2010), ok(SOUTH)]
    )
    result = provider.get_routes(CHICAGO, DENVER)
    assert len(result.routes) == 2
    assert route.call_count == 4
    assert "The left-side alternative could not be routed." in result.warnings


@respx.mock
def test_via_timeout_is_not_retried_with_smaller_offset(provider):
    route = respx.post(URL).mock(
        side_effect=[ok(PRIMARY), httpx.ReadTimeout("x"), httpx.ReadTimeout("x"), ok(SOUTH)]
    )
    result = provider.get_routes(CHICAGO, DENVER)
    assert len(result.routes) == 2
    assert route.call_count == 4  # 1 primary + 2 (timeout + transport retry) + 1 right


@respx.mock
def test_excessive_detour_is_rejected(provider):
    detour = feature(geometry(CHICAGO, DENVER, bulge_deg=4), 1600, 25)
    respx.post(URL).mock(side_effect=[ok(PRIMARY), ok(detour), ok(SOUTH)])
    result = provider.get_routes(CHICAGO, DENVER)
    assert len(result.routes) == 2
    assert "The left-side alternative was an excessive detour and was skipped." in result.warnings


@respx.mock
def test_invalid_via_geometry_is_skipped(provider):
    degenerate = feature([[CHICAGO.lon, CHICAGO.lat]] * 2, 0, 0)
    respx.post(URL).mock(side_effect=[ok(PRIMARY), ok(degenerate), ok({"bad": "feature"})])
    result = provider.get_routes(CHICAGO, DENVER)
    assert len(result.routes) == 1


@respx.mock
def test_short_trip_uses_native_alternatives(provider):
    a = feature(geometry(CHICAGO, NEAR_CHICAGO), 12, 0.4)
    b = feature(geometry(CHICAGO, NEAR_CHICAGO, bulge_deg=0.08), 14, 0.5)
    c = feature(geometry(CHICAGO, NEAR_CHICAGO, bulge_deg=-0.08), 13, 0.45)
    route = respx.post(URL).mock(return_value=ok(a, b, c))

    result = provider.get_routes(CHICAGO, NEAR_CHICAGO)

    assert route.call_count == 1
    body = json.loads(route.calls[0].request.content)
    assert body["alternative_routes"]["target_count"] == 3
    assert result.strategy == "native_alternatives"
    assert [r.source for r in result.routes] == [
        RouteSource.PRIMARY,
        RouteSource.NATIVE_ALTERNATIVE,
        RouteSource.NATIVE_ALTERNATIVE,
    ]


@respx.mock
def test_short_trip_with_single_native_route_reports_fewer_routes(provider):
    respx.post(URL).mock(return_value=ok(feature(geometry(CHICAGO, NEAR_CHICAGO), 12, 0.4)))
    result = provider.get_routes(CHICAGO, NEAR_CHICAGO)
    assert len(result.routes) == 1
    assert result.strategy == "native_alternatives"
    assert any("Only 1 distinct route" in w for w in result.warnings)


@respx.mock
def test_native_limit_rejection_falls_back_to_via_points(provider):
    route = respx.post(URL).mock(
        side_effect=[
            ors_error(400, 2004),
            ok(feature(geometry(CHICAGO, NEAR_CHICAGO), 70, 1.5)),
            ok(feature(geometry(CHICAGO, NEAR_CHICAGO, bulge_deg=0.1), 75, 1.6)),
            ok(feature(geometry(CHICAGO, NEAR_CHICAGO, bulge_deg=-0.1), 74, 1.6)),
        ]
    )
    result = provider.get_routes(CHICAGO, NEAR_CHICAGO)
    assert route.call_count == 4
    assert result.strategy == "via_points"
    assert len(result.routes) == 3


@respx.mock
@pytest.mark.parametrize("response", [ors_error(404, 2010), ors_error(404, 2009), ok()])
def test_no_primary_route_raises_no_route_found(provider, response):
    respx.post(URL).mock(return_value=response)
    with pytest.raises(NoRouteFoundError):
        provider.get_routes(CHICAGO, DENVER)


@respx.mock
def test_route_too_long_raises_no_route_found_with_reason(provider):
    respx.post(URL).mock(return_value=ors_error(400, 2004))
    with pytest.raises(NoRouteFoundError, match="maximum route length"):
        provider.get_routes(CHICAGO, DENVER)


@respx.mock
def test_degenerate_primary_route_raises_no_route_found(provider):
    respx.post(URL).mock(return_value=ok(feature(geometry(CHICAGO, DENVER), 0, 0)))
    with pytest.raises(NoRouteFoundError):
        provider.get_routes(CHICAGO, DENVER)


@respx.mock
def test_rate_limited_primary(provider):
    respx.post(URL).mock(return_value=httpx.Response(429))
    with pytest.raises(ProviderRateLimitedError):
        provider.get_routes(CHICAGO, DENVER)


@respx.mock
def test_primary_timeout_after_one_retry(provider):
    route = respx.post(URL).mock(side_effect=httpx.ConnectTimeout("down"))
    with pytest.raises(ProviderTimeoutError):
        provider.get_routes(CHICAGO, DENVER)
    assert route.call_count == 2


@respx.mock
def test_transient_503_is_retried_once(provider):
    respx.post(URL).mock(side_effect=[httpx.Response(503), ok(PRIMARY), ok(NORTH), ok(SOUTH)])
    assert len(provider.get_routes(CHICAGO, DENVER).routes) == 3


@respx.mock
@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, text="<html>not json</html>"),
        httpx.Response(200, json={"unexpected": True}),
        httpx.Response(401, json={"error": "Access to this API has been disallowed"}),
        ors_error(400, 2003),
    ],
)
def test_invalid_primary_responses_raise_provider_error(provider, response):
    respx.post(URL).mock(return_value=response)
    with pytest.raises(ProviderError):
        provider.get_routes(CHICAGO, DENVER)


def test_missing_api_key_raises_configuration_error():
    with httpx.Client() as client:
        provider = OrsRoutingProvider(api_key="", base_url=BASE, client=client)
        with pytest.raises(ProviderConfigurationError):
            provider.get_routes(CHICAGO, DENVER)
