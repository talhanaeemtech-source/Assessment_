"""Checkpoint placement along route geometry (FR-2) and the miles each one represents.

Placement: checkpoints sit at 0, I, 2I, … miles along the actual polyline (never a
straight origin→destination line), plus the destination.

Distance scale: the polyline's haversine length differs slightly from the provider's
road distance (geometry simplification). Cumulative distances are rescaled so that the
destination sits exactly at the provider-reported distance. "Every 25 miles" then
matches the odometer distance the driver sees.

Represented miles (A-10, midpoint attribution): checkpoint *k* covers
``[(d[k-1] + d[k]) / 2, (d[k] + d[k+1]) / 2]``. The origin starts at 0 and the
destination ends at the total. The segments tile the route exactly once, so risk miles
reconcile with route distance and nothing is double counted. A short final segment
naturally gets fewer miles.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from apps.trips.domain.exceptions import TripAnalysisError
from apps.trips.domain.geo import cumulative_miles, dedupe_consecutive, point_at_distance
from apps.trips.domain.models import Coordinate

# Two positions closer than this are treated as the same point (avoids a near-duplicate
# destination checkpoint when the route length is an exact multiple of the interval).
POSITION_EPSILON_MILES = 1e-6


class InvalidRouteGeometryError(TripAnalysisError):
    code = "invalid_route_geometry"
    default_message = "The routing provider returned a route without usable geometry."


@dataclass(frozen=True, slots=True)
class CheckpointLocation:
    index: int
    coordinate: Coordinate
    distance_miles: float
    segment_start_miles: float
    segment_end_miles: float
    is_origin: bool
    is_destination: bool

    @property
    def segment_miles(self) -> float:
        return self.segment_end_miles - self.segment_start_miles


def checkpoint_positions(total_miles: float, interval_miles: float) -> list[float]:
    """Distances 0, I, 2I, … strictly below the total, followed by the total itself."""
    if interval_miles <= 0:
        raise ValueError("interval_miles must be positive")
    if total_miles <= 0:
        return [0.0]
    positions: list[float] = []
    k = 0
    # Multiply rather than accumulate, so floating-point error does not drift.
    while (position := k * interval_miles) < total_miles - POSITION_EPSILON_MILES:
        positions.append(position)
        k += 1
    positions.append(total_miles)
    return positions


def generate_checkpoints(
    geometry: Sequence[Coordinate],
    interval_miles: float,
    total_distance_miles: float | None = None,
) -> list[CheckpointLocation]:
    """Place checkpoints along ``geometry``.

    ``total_distance_miles``: provider road distance to scale to. Defaults to the
    geometry's own haversine length.
    """
    points = dedupe_consecutive(geometry)
    if len(points) < 2:
        raise InvalidRouteGeometryError(details={"vertex_count": len(points)})

    raw_cumulative = cumulative_miles(points)
    geometry_length = raw_cumulative[-1]
    if geometry_length <= 0:
        raise InvalidRouteGeometryError(details={"geometry_length_miles": geometry_length})

    total = geometry_length if total_distance_miles is None else total_distance_miles
    if total <= 0:
        raise InvalidRouteGeometryError(details={"total_distance_miles": total})
    scale = total / geometry_length
    cumulative = [d * scale for d in raw_cumulative]

    positions = checkpoint_positions(total, interval_miles)
    last = len(positions) - 1
    checkpoints: list[CheckpointLocation] = []
    for k, position in enumerate(positions):
        start = 0.0 if k == 0 else (positions[k - 1] + position) / 2
        end = total if k == last else (position + positions[k + 1]) / 2
        checkpoints.append(
            CheckpointLocation(
                index=k,
                coordinate=point_at_distance(points, cumulative, position),
                distance_miles=position,
                segment_start_miles=start,
                segment_end_miles=end,
                is_origin=k == 0,
                is_destination=k == last,
            )
        )
    return checkpoints
