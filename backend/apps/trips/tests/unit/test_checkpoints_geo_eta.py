"""Geometry, checkpoint placement, represented miles and proportional ETA."""

import itertools
from datetime import UTC, datetime, timedelta, timezone

import pytest

from apps.trips.domain.checkpoints import (
    InvalidRouteGeometryError,
    checkpoint_positions,
    generate_checkpoints,
)
from apps.trips.domain.eta import proportional_eta
from apps.trips.domain.geo import (
    cumulative_miles,
    haversine_miles,
    initial_bearing,
    offset_point,
    point_at_distance,
)
from apps.trips.domain.models import Coordinate, InvalidCoordinateError
from apps.trips.domain.units import meters_to_miles, miles_to_meters, seconds_to_hours

# One degree of latitude on the mean-radius sphere, in miles.
MILES_PER_DEG_LAT = haversine_miles(Coordinate(0, 0), Coordinate(1, 0))


def straight_north(miles: float, vertices: int = 50) -> list[Coordinate]:
    """A meridian polyline starting at (40, -100) and running ``miles`` north."""
    span = miles / MILES_PER_DEG_LAT
    return [Coordinate(40 + span * i / (vertices - 1), -100) for i in range(vertices)]


# --- units / geo --------------------------------------------------------------


def test_unit_conversions():
    assert meters_to_miles(1609.344) == pytest.approx(1.0)
    assert miles_to_meters(1.0) == pytest.approx(1609.344)
    assert seconds_to_hours(5400) == pytest.approx(1.5)


def test_haversine_known_distance_chicago_to_denver():
    chicago = Coordinate(41.8781, -87.6298)
    denver = Coordinate(39.7392, -104.9903)
    assert haversine_miles(chicago, denver) == pytest.approx(920, rel=0.01)


def test_haversine_zero_and_symmetric():
    a, b = Coordinate(10, 20), Coordinate(11, 21)
    assert haversine_miles(a, a) == 0
    assert haversine_miles(a, b) == pytest.approx(haversine_miles(b, a))


@pytest.mark.parametrize(
    ("lat", "lon"), [(91, 0), (-91, 0), (0, 181), (0, -181), (float("nan"), 0)]
)
def test_coordinate_validation(lat, lon):
    with pytest.raises(InvalidCoordinateError):
        Coordinate(lat, lon)


def test_point_at_distance_interpolates_within_segment():
    points = [Coordinate(0, 0), Coordinate(1, 0), Coordinate(2, 0)]
    cumulative = cumulative_miles(points)
    midpoint = point_at_distance(points, cumulative, cumulative[-1] * 0.75)
    assert midpoint.lat == pytest.approx(1.5)
    assert point_at_distance(points, cumulative, -5) == points[0]
    assert point_at_distance(points, cumulative, 1e9) == points[-1]


def test_offset_point_and_bearing_round_trip():
    origin = Coordinate(40, -100)
    east = offset_point(origin, 90, 20)
    assert haversine_miles(origin, east) == pytest.approx(20, rel=1e-6)
    assert initial_bearing(origin, east) == pytest.approx(90, abs=0.2)
    assert initial_bearing(origin, Coordinate(41, -100)) == pytest.approx(0, abs=1e-9)


# --- checkpoint positions ----------------------------------------------------------


def test_positions_include_origin_and_destination():
    assert checkpoint_positions(60, 25) == [0, 25, 50, 60]


def test_positions_exact_multiple_has_no_duplicate_destination():
    assert checkpoint_positions(50, 25) == [0, 25, 50]


def test_positions_route_shorter_than_interval():
    assert checkpoint_positions(7, 25) == [0, 7]


def test_positions_do_not_drift_over_long_routes():
    positions = checkpoint_positions(2500.0, 10)
    assert len(positions) == 251
    assert positions[-2] == pytest.approx(2490.0, abs=1e-9)


def test_positions_reject_non_positive_interval():
    with pytest.raises(ValueError, match="interval"):
        checkpoint_positions(10, 0)


# --- generate_checkpoints ----------------------------------------------------------


@pytest.mark.parametrize("interval", [10, 25, 50])
def test_checkpoints_are_on_route_at_interval(interval):
    route_miles = 137.0
    checkpoints = generate_checkpoints(straight_north(route_miles), interval)
    start = checkpoints[0].coordinate

    for cp in checkpoints:
        assert haversine_miles(start, cp.coordinate) == pytest.approx(cp.distance_miles, abs=1e-6)
        assert cp.coordinate.lon == pytest.approx(-100)
    assert [cp.distance_miles for cp in checkpoints[:-1]] == [
        pytest.approx(k * interval) for k in range(len(checkpoints) - 1)
    ]
    assert checkpoints[-1].distance_miles == pytest.approx(route_miles)
    assert checkpoints[0].is_origin
    assert checkpoints[-1].is_destination


def test_represented_miles_tile_route_exactly_with_partial_final_segment():
    checkpoints = generate_checkpoints(straight_north(60), 25)
    # positions 0, 25, 50, 60 → midpoints 12.5, 37.5, 55
    assert [round(cp.segment_miles, 6) for cp in checkpoints] == [12.5, 25.0, 17.5, 5.0]
    assert sum(cp.segment_miles for cp in checkpoints) == pytest.approx(60.0)
    for previous, current in itertools.pairwise(checkpoints):
        assert previous.segment_end_miles == pytest.approx(current.segment_start_miles)
    assert checkpoints[0].segment_start_miles == 0
    assert checkpoints[-1].segment_end_miles == pytest.approx(60.0)


def test_scaled_to_provider_distance():
    geometry = straight_north(100)
    checkpoints = generate_checkpoints(geometry, 25, total_distance_miles=110.0)
    assert checkpoints[-1].distance_miles == pytest.approx(110.0)
    assert sum(cp.segment_miles for cp in checkpoints) == pytest.approx(110.0)
    # 25 provider miles ≈ 22.73 geometry miles along the polyline
    expected_geo = 25 * 100 / 110
    assert haversine_miles(geometry[0], checkpoints[1].coordinate) == pytest.approx(expected_geo)


def test_follows_polyline_not_straight_line():
    # An L-shaped route: 1° north, then 1° east. The straight line would cut the corner.
    geometry = [Coordinate(40, -100), Coordinate(41, -100), Coordinate(41, -99)]
    total = cumulative_miles(geometry)[-1]
    corner_distance = haversine_miles(geometry[0], geometry[1])
    checkpoints = generate_checkpoints(geometry, corner_distance)
    assert checkpoints[1].coordinate.lat == pytest.approx(41.0)
    assert checkpoints[1].coordinate.lon == pytest.approx(-100.0)
    assert checkpoints[-1].distance_miles == pytest.approx(total)


def test_duplicate_vertices_are_ignored():
    geometry = [Coordinate(40, -100), Coordinate(40, -100), Coordinate(40.5, -100)]
    checkpoints = generate_checkpoints(geometry, 10)
    assert checkpoints[-1].coordinate == Coordinate(40.5, -100)


@pytest.mark.parametrize(
    "geometry",
    [[], [Coordinate(1, 1)], [Coordinate(1, 1), Coordinate(1, 1)]],
)
def test_invalid_geometry_raises(geometry):
    with pytest.raises(InvalidRouteGeometryError):
        generate_checkpoints(geometry, 25)


def test_zero_provider_distance_raises():
    with pytest.raises(InvalidRouteGeometryError):
        generate_checkpoints(straight_north(10), 25, total_distance_miles=0)


# --- ETA ---------------------------------------------------------------------------


def test_eta_is_proportional_and_utc():
    departure = datetime(2026, 12, 5, 8, 0, tzinfo=timezone(timedelta(hours=-6)))  # 14:00Z
    eta = proportional_eta(
        departure, total_duration_seconds=10 * 3600, cumulative_miles=150, total_miles=600
    )
    assert eta == datetime(2026, 12, 5, 16, 30, tzinfo=UTC)
    assert eta.tzinfo is UTC


def test_eta_at_origin_and_destination():
    departure = datetime(2026, 12, 5, 12, tzinfo=UTC)
    assert proportional_eta(departure, 3600, 0, 100) == departure
    assert proportional_eta(departure, 3600, 100, 100) == departure + timedelta(hours=1)


def test_eta_zero_distance_route_is_departure():
    departure = datetime(2026, 12, 5, 12, tzinfo=UTC)
    assert proportional_eta(departure, 3600, 0, 0) == departure


def test_eta_clamps_out_of_range_distance():
    departure = datetime(2026, 12, 5, 12, tzinfo=UTC)
    assert proportional_eta(departure, 3600, 150, 100) == departure + timedelta(hours=1)


def test_eta_rejects_naive_datetime():
    with pytest.raises(ValueError, match="timezone-aware"):
        proportional_eta(datetime(2026, 12, 5, 12), 3600, 10, 100)  # noqa: DTZ001


def test_eta_across_dst_change_uses_absolute_time():
    # US DST ended 2026-11-01 at 02:00 local; offsets are carried explicitly.
    departure = datetime(2026, 11, 1, 0, 30, tzinfo=timezone(timedelta(hours=-5)))
    eta = proportional_eta(departure, 3 * 3600, 50, 50)
    assert eta == datetime(2026, 11, 1, 8, 30, tzinfo=UTC)
