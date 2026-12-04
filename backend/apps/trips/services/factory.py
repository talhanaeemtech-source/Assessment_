"""Composition root: builds services with concrete providers from settings.

One HTTPX client per process gives connection pooling across requests. Views get their
dependencies from here, and tests replace these functions with fakes.
"""

from __future__ import annotations

from functools import cache

import httpx
from django.conf import settings

from apps.trips.providers.geocoding.base import GeocodingProvider
from apps.trips.providers.geocoding.ors_provider import OrsGeocodingProvider
from apps.trips.providers.http import build_client
from apps.trips.providers.routing.ors_provider import OrsRoutingProvider
from apps.trips.providers.weather.open_meteo_provider import OpenMeteoProvider
from apps.trips.services.analysis_service import TripAnalysisService


@cache
def _http_client() -> httpx.Client:
    return build_client()


def get_analysis_service() -> TripAnalysisService:
    client = _http_client()
    return TripAnalysisService(
        routing=OrsRoutingProvider(
            api_key=settings.ORS_API_KEY, base_url=settings.ORS_BASE_URL, client=client
        ),
        weather=OpenMeteoProvider(base_url=settings.OPEN_METEO_BASE_URL, client=client),
    )


def get_geocoding_provider() -> GeocodingProvider:
    return OrsGeocodingProvider(
        api_key=settings.ORS_API_KEY,
        base_url=settings.ORS_BASE_URL,
        client=_http_client(),
        countries=settings.GEOCODING_COUNTRIES,
    )
