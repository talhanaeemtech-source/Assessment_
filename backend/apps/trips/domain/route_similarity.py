"""Route overlap measurement, used to reject near-duplicate alternatives.

Method: resample both polylines at a fixed spacing. Put the reference route's samples
into a lat/lon grid. Then count the fraction of the candidate's samples that land in
an occupied cell or one of its 8 neighbours. Cell size ≈ 0.01° (~0.7 mi of latitude).
Cost is linear in route length: no pairwise distance matrix.
"""

from __future__ import annotations

import math
from collections.abc import Sequence

from apps.trips.domain.geo import cumulative_miles, dedupe_consecutive, point_at_distance
from apps.trips.domain.models import Coordinate

GRID_CELL_DEGREES = 0.01
MIN_SAMPLE_SPACING_MILES = 0.2
MAX_SAMPLES = 5000

Cell = tuple[int, int]


def resample(geometry: Sequence[Coordinate]) -> list[Coordinate]:
    points = dedupe_consecutive(geometry)
    if len(points) < 2:
        return list(points)
    cumulative = cumulative_miles(points)
    total = cumulative[-1]
    spacing = max(MIN_SAMPLE_SPACING_MILES, total / MAX_SAMPLES)
    count = max(2, math.floor(total / spacing) + 1)
    return [point_at_distance(points, cumulative, total * i / (count - 1)) for i in range(count)]


def _cell(point: Coordinate) -> Cell:
    return (math.floor(point.lat / GRID_CELL_DEGREES), math.floor(point.lon / GRID_CELL_DEGREES))


def _occupied_cells(samples: Sequence[Coordinate]) -> set[Cell]:
    return {_cell(p) for p in samples}


def overlap_fraction(candidate: Sequence[Coordinate], reference: Sequence[Coordinate]) -> float:
    """Fraction (0–1) of the candidate route that lies along the reference route."""
    candidate_samples = resample(candidate)
    if not candidate_samples:
        return 0.0
    occupied = _occupied_cells(resample(reference))
    near = 0
    for sample in candidate_samples:
        lat_i, lon_i = _cell(sample)
        if any(
            (lat_i + d_lat, lon_i + d_lon) in occupied
            for d_lat in (-1, 0, 1)
            for d_lon in (-1, 0, 1)
        ):
            near += 1
    return near / len(candidate_samples)
