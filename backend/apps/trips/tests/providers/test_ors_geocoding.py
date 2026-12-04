import httpx
import pytest
import respx

from apps.trips.domain.exceptions import (
    ProviderConfigurationError,
    ProviderError,
    ProviderRateLimitedError,
)
from apps.trips.domain.models import Coordinate
from apps.trips.providers.geocoding.ors_provider import OrsGeocodingProvider

BASE = "https://ors.test"
URL = f"{BASE}/pelias/v1/autocomplete"


def place(label, lon, lat):
    return {"geometry": {"coordinates": [lon, lat]}, "properties": {"label": label}}


@pytest.fixture
def provider():
    with httpx.Client() as client:
        yield OrsGeocodingProvider(api_key="k", base_url=BASE, client=client, countries="US,CA")


@respx.mock
def test_search_normalizes_results_and_sends_filters(provider):
    route = respx.get(URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "features": [
                    place("Chicago, IL, USA", -87.63, 41.88),
                    {"geometry": {"coordinates": [999, 999]}, "properties": {"label": "bad"}},
                    {"properties": {"label": "no geometry"}},
                    place("Chicago Heights, IL, USA", -87.64, 41.51),
                ]
            },
        )
    )
    results = provider.search("Chicago", limit=5)
    assert [p.label for p in results] == ["Chicago, IL, USA", "Chicago Heights, IL, USA"]
    assert results[0].coordinate == Coordinate(41.88, -87.63)
    request = route.calls[0].request
    assert request.url.params["text"] == "Chicago"
    assert request.url.params["size"] == "5"
    assert request.url.params["boundary.country"] == "US,CA"
    assert request.headers["Authorization"] == "k"


@respx.mock
def test_search_limits_results(provider):
    respx.get(URL).mock(
        return_value=httpx.Response(
            200, json={"features": [place(f"Place {i}", -90, 40) for i in range(8)]}
        )
    )
    assert len(provider.search("Place", limit=3)) == 3


@respx.mock
@pytest.mark.parametrize(
    ("response", "error"),
    [
        (httpx.Response(429), ProviderRateLimitedError),
        (httpx.Response(400, json={}), ProviderError),
        (httpx.Response(200, json={"no": "features"}), ProviderError),
    ],
)
def test_search_errors(provider, response, error):
    respx.get(URL).mock(return_value=response)
    with pytest.raises(error):
        provider.search("Chicago", limit=5)


def test_search_requires_api_key():
    with httpx.Client() as client:
        provider = OrsGeocodingProvider(api_key="", base_url=BASE, client=client)
        with pytest.raises(ProviderConfigurationError):
            provider.search("x", limit=5)
