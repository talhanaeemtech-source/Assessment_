"""Geodesic helpers.

Distances use the haversine formula on a spherical Earth (mean radius). The error
against the WGS-84 ellipsoid is at most about 0.5%, well below forecast-grid
resolution. Positions *within* one polyline segment are interpolated linearly in
lat/lon. Routing polylines have vertices every few hundred metres, so the linear
error is negligible at that scale.
"""

from __future__ import annotations

import itertools
import math
from bisect import bisect_right
from collections.abc import Sequence

from apps.trips.domain.models import Coordinate
from apps.trips.domain.units import meters_to_miles

EARTH_MEAN_RADIUS_M = 6_371_008.8


def haversine_miles(a: Coordinate, b: Coordinate) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    dlat = lat2 - lat1
    dlon = lon2 - lon1
    h = math.sin(dlat / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin(dlon / 2) ** 2
    return meters_to_miles(2 * EARTH_MEAN_RADIUS_M * math.asin(min(1.0, math.sqrt(h))))


def dedupe_consecutive(points: Sequence[Coordinate]) -> list[Coordinate]:
    """Drop consecutive identical vertices (zero-length segments)."""
    result: list[Coordinate] = []
    for point in points:
        if not result or point != result[-1]:
            result.append(point)
    return result


def cumulative_miles(points: Sequence[Coordinate]) -> list[float]:
    """Cumulative distance at each vertex, starting at 0.0."""
    totals = [0.0]
    for previous, current in itertools.pairwise(points):
        totals.append(totals[-1] + haversine_miles(previous, current))
    return totals


def interpolate(a: Coordinate, b: Coordinate, fraction: float) -> Coordinate:
    fraction = min(1.0, max(0.0, fraction))
    return Coordinate(a.lat + (b.lat - a.lat) * fraction, a.lon + (b.lon - a.lon) * fraction)


def point_at_distance(
    points: Sequence[Coordinate], cumulative: Sequence[float], distance: float
) -> Coordinate:
    """Point that lies ``distance`` along the polyline (same units as ``cumulative``)."""
    if distance <= 0:
        return points[0]
    if distance >= cumulative[-1]:
        return points[-1]
    # Index of the first vertex strictly beyond ``distance``; the segment is [i-1, i].
    i = bisect_right(cumulative, distance)
    start, end = cumulative[i - 1], cumulative[i]
    fraction = (distance - start) / (end - start) if end > start else 0.0
    return interpolate(points[i - 1], points[i], fraction)


def offset_point(origin: Coordinate, bearing_degrees: float, distance_miles: float) -> Coordinate:
    """Destination point from ``origin`` along a great-circle bearing (for corridor sampling)."""
    angular = (distance_miles * 1609.344) / EARTH_MEAN_RADIUS_M
    bearing = math.radians(bearing_degrees)
    lat1, lon1 = math.radians(origin.lat), math.radians(origin.lon)
    lat2 = math.asin(
        math.sin(lat1) * math.cos(angular) + math.cos(lat1) * math.sin(angular) * math.cos(bearing)
    )
    lon2 = lon1 + math.atan2(
        math.sin(bearing) * math.sin(angular) * math.cos(lat1),
        math.cos(angular) - math.sin(lat1) * math.sin(lat2),
    )
    lat = max(-90.0, min(90.0, math.degrees(lat2)))
    lon = (math.degrees(lon2) + 540.0) % 360.0 - 180.0
    return Coordinate(lat, lon)


def initial_bearing(a: Coordinate, b: Coordinate) -> float:
    """Initial great-circle bearing from a to b, in degrees [0, 360)."""
    lat1, lat2 = math.radians(a.lat), math.radians(b.lat)
    dlon = math.radians(b.lon - a.lon)
    x = math.sin(dlon) * math.cos(lat2)
    y = math.cos(lat1) * math.sin(lat2) - math.sin(lat1) * math.cos(lat2) * math.cos(dlon)
    return (math.degrees(math.atan2(x, y)) + 360.0) % 360.0


def simplify(points: Sequence[Coordinate], tolerance_degrees: float) -> list[Coordinate]:
    """Ramer–Douglas–Peucker simplification in lat/lon space (display only).

    Used to shrink route geometry sent to the browser. Checkpoints are always computed on
    the full-resolution geometry, never on the simplified one.
    """
    if len(points) <= 2:
        return list(points)
    keep = [False] * len(points)
    keep[0] = keep[-1] = True
    stack = [(0, len(points) - 1)]
    while stack:
        start, end = stack.pop()
        a, b = points[start], points[end]
        dx, dy = b.lon - a.lon, b.lat - a.lat
        norm = math.hypot(dx, dy)
        max_distance, index = 0.0, -1
        for i in range(start + 1, end):
            p = points[i]
            if norm == 0:
                distance = math.hypot(p.lon - a.lon, p.lat - a.lat)
            else:
                distance = abs(dy * (p.lon - a.lon) - dx * (p.lat - a.lat)) / norm
            if distance > max_distance:
                max_distance, index = distance, i
        if index != -1 and max_distance > tolerance_degrees:
            keep[index] = True
            stack.append((start, index))
            stack.append((index, end))
    return [p for p, k in zip(points, keep, strict=True) if k]
