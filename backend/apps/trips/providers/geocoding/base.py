"""Geocoding provider contract."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from apps.trips.domain.models import Coordinate


@dataclass(frozen=True, slots=True)
class Place:
    label: str
    coordinate: Coordinate


class GeocodingProvider(Protocol):
    def search(self, text: str, limit: int) -> list[Place]: ...
