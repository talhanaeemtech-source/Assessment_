"""Heatmap sample points along the trip corridor (FR-6, A-11).

For every route: points at a regular spacing along the geometry, plus one point on each
side at a fixed lateral offset, perpendicular to the local direction of travel. Points
are snapped to a coarse grid and de-duplicated across routes, then capped.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence

from apps.trips.domain.checkpoints import checkpoint_positions
from apps.trips.domain.geo import (
    cumulative_miles,
    dedupe_consecutive,
    initial_bearing,
    offset_point,
    point_at_distance,
)
from apps.trips.domain.models import Coordinate

CORRIDOR_HALF_WIDTH_MILES = 20.0
MIN_SPACING_MILES = 15.0
TARGET_SAMPLES_PER_ROUTE = 24
HEATMAP_GRID_DEGREES = 0.1  # ~7 mi; coarser than checkpoint weather, adequate for a heatmap
BEARING_WINDOW_MILES = 1.0


def snap(point: Coordinate, grid_degrees: float) -> Coordinate:
    return Coordinate(
        round(round(point.lat / grid_degrees) * grid_degrees, 6),
        round(round(point.lon / grid_degrees) * grid_degrees, 6),
    )


def _route_samples(geometry: Sequence[Coordinate]) -> list[Coordinate]:
    points = dedupe_consecutive(geometry)
    if len(points) < 2:
        return list(points)
    cumulative = cumulative_miles(points)
    total = cumulative[-1]
    spacing = max(MIN_SPACING_MILES, total / TARGET_SAMPLES_PER_ROUTE)
    samples: list[Coordinate] = []
    for distance in checkpoint_positions(total, spacing):
        center = point_at_distance(points, cumulative, distance)
        behind = point_at_distance(points, cumulative, distance - BEARING_WINDOW_MILES)
        ahead = point_at_distance(points, cumulative, distance + BEARING_WINDOW_MILES)
        bearing = initial_bearing(behind, ahead) if behind != ahead else 0.0
        samples.append(center)
        for side in (-90.0, 90.0):
            samples.append(offset_point(center, (bearing + side) % 360, CORRIDOR_HALF_WIDTH_MILES))
    return samples


def thin_evenly(points: Sequence[Coordinate], limit: int) -> list[Coordinate]:
    """Keep at most ``limit`` points, spread evenly through the sequence."""
    if limit <= 0:
        return []
    if len(points) <= limit:
        return list(points)
    step = len(points) / limit
    return [points[int(i * step)] for i in range(limit)]


def build_corridor(geometries: Iterable[Sequence[Coordinate]]) -> list[Coordinate]:
    seen: set[Coordinate] = set()
    corridor: list[Coordinate] = []
    for geometry in geometries:
        for sample in _route_samples(geometry):
            snapped = snap(sample, HEATMAP_GRID_DEGREES)
            if snapped not in seen:
                seen.add(snapped)
                corridor.append(snapped)
    return corridor
