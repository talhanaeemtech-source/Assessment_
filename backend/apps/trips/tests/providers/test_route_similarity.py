import pytest

from apps.trips.domain.models import Coordinate
from apps.trips.domain.route_similarity import overlap_fraction, resample


def line(lat0, lon0, lat1, lon1, n=20):
    return [
        Coordinate(lat0 + (lat1 - lat0) * i / (n - 1), lon0 + (lon1 - lon0) * i / (n - 1))
        for i in range(n)
    ]


def test_identical_routes_fully_overlap():
    route = line(40, -100, 41, -95)
    assert overlap_fraction(route, route) == 1.0


def test_parallel_routes_far_apart_do_not_overlap():
    assert overlap_fraction(line(40, -100, 40, -95), line(41, -100, 41, -95)) == 0.0


def test_partially_shared_route():
    reference = line(40, -100, 40, -95)
    # First half shared, then diverges one degree north.
    candidate = line(40, -100, 40, -97.5) + line(40, -97.5, 41, -95)[1:]
    assert overlap_fraction(candidate, reference) == pytest.approx(0.5, abs=0.1)


def test_resample_is_bounded_for_long_routes():
    assert len(resample(line(25, -125, 49, -67, n=5))) <= 5001


def test_degenerate_candidate():
    assert overlap_fraction([], line(40, -100, 41, -100)) == 0.0
