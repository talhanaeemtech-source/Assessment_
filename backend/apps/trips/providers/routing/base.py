"""Routing provider contract. Implementations return normalized domain Routes only."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from apps.trips.domain.models import Coordinate, Route


@dataclass(frozen=True, slots=True)
class RouteSet:
    routes: tuple[Route, ...]
    strategy: str
    """'native_alternatives' or 'via_points': how the alternatives were requested."""
    warnings: tuple[str, ...] = field(default_factory=tuple)


class RoutingProvider(Protocol):
    def get_routes(self, origin: Coordinate, destination: Coordinate) -> RouteSet: ...
