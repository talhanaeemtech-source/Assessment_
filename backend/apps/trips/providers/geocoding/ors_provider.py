"""OpenRouteService (Pelias) autocomplete adapter."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from apps.trips.domain.exceptions import ProviderConfigurationError, ProviderError
from apps.trips.domain.models import Coordinate, InvalidCoordinateError
from apps.trips.providers.geocoding.base import Place
from apps.trips.providers.http import UpstreamHTTPError, send_json

logger = logging.getLogger(__name__)

PROVIDER = "openrouteservice-geocoding"


class OrsGeocodingProvider:
    def __init__(
        self, *, api_key: str, base_url: str, client: httpx.Client, countries: str = ""
    ) -> None:
        self._api_key = api_key
        self._url = f"{base_url.rstrip('/')}/pelias/v1/autocomplete"
        self._client = client
        self._countries = countries

    def search(self, text: str, limit: int) -> list[Place]:
        if not self._api_key:
            raise ProviderConfigurationError(PROVIDER)
        params: dict[str, str | int] = {"text": text, "size": limit}
        if self._countries:
            params["boundary.country"] = self._countries
        try:
            payload = send_json(
                PROVIDER,
                lambda: self._client.get(
                    self._url, params=params, headers={"Authorization": self._api_key}
                ),
            )
        except UpstreamHTTPError as exc:
            raise ProviderError(PROVIDER, details={"status": exc.status_code}) from exc

        features = payload.get("features") if isinstance(payload, dict) else None
        if not isinstance(features, list):
            raise ProviderError(PROVIDER, details={"reason": "missing_features"})
        places = [p for p in (self._parse(f) for f in features) if p is not None]
        return places[:limit]

    @staticmethod
    def _parse(feature: Any) -> Place | None:
        try:
            lon, lat = feature["geometry"]["coordinates"][:2]
            label = str(feature["properties"]["label"]).strip()
            coordinate = Coordinate(float(lat), float(lon))
        except (KeyError, TypeError, ValueError, InvalidCoordinateError):
            logger.info("skipping malformed geocoding feature")
            return None
        return Place(label, coordinate) if label else None
