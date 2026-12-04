"""CORS: only the configured frontend origin may call the API from a browser."""

import pytest
from django.core.exceptions import ImproperlyConfigured
from django.test import Client, override_settings

from config.settings import validate_cors_origins

NETLIFY = "https://weather-routing.netlify.app"


@pytest.fixture
def client() -> Client:
    return Client()


@override_settings(CORS_ALLOWED_ORIGINS=[NETLIFY])
def test_configured_origin_is_allowed(client):
    response = client.get("/api/v1/health/", HTTP_ORIGIN=NETLIFY)
    assert response["Access-Control-Allow-Origin"] == NETLIFY
    assert "Access-Control-Allow-Credentials" not in response


@override_settings(CORS_ALLOWED_ORIGINS=[NETLIFY])
@pytest.mark.parametrize(
    "origin",
    [
        "https://evil.example.com",
        "https://other-site.netlify.app",  # another Netlify site
        "https://deploy-preview-1--weather-routing.netlify.app",  # previews are not trusted
        "http://weather-routing.netlify.app",  # plain http
    ],
)
def test_other_origins_get_no_cors_headers(client, origin):
    response = client.get("/api/v1/health/", HTTP_ORIGIN=origin)
    assert "Access-Control-Allow-Origin" not in response


@override_settings(CORS_ALLOWED_ORIGINS=[NETLIFY])
def test_preflight_for_analysis_post(client):
    response = client.options(
        "/api/v1/trips/analyze/",
        HTTP_ORIGIN=NETLIFY,
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="content-type",
    )
    assert response.status_code == 200
    assert response["Access-Control-Allow-Origin"] == NETLIFY
    assert "POST" in response["Access-Control-Allow-Methods"]


def test_request_id_header_is_readable_cross_origin(client):
    with override_settings(CORS_ALLOWED_ORIGINS=[NETLIFY]):
        response = client.get("/api/v1/health/", HTTP_ORIGIN=NETLIFY)
    assert "x-request-id" in response["Access-Control-Expose-Headers"].lower()


@pytest.mark.parametrize("origin", [NETLIFY, "https://api.example.com:8443"])
def test_valid_production_origins(origin):
    assert validate_cors_origins([origin], debug=False) == [origin]


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://*.netlify.app",
        "http://weather-routing.netlify.app",
        "https://weather-routing.netlify.app/",
        "https://weather-routing.netlify.app/app",
        "http://localhost:5173",  # dev origins are rejected in production
        "null",
    ],
)
def test_unsafe_origins_rejected_in_production(origin):
    with pytest.raises(ImproperlyConfigured):
        validate_cors_origins([origin], debug=False)


def test_localhost_allowed_only_in_debug():
    assert validate_cors_origins(["http://localhost:5173"], debug=True) == ["http://localhost:5173"]
