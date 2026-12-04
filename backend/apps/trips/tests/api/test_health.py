import uuid

import pytest
from rest_framework.test import APIClient


@pytest.fixture
def client() -> APIClient:
    return APIClient()


def test_health_returns_ok_with_request_id(client: APIClient) -> None:
    response = client.get("/api/v1/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
    uuid.UUID(response["X-Request-ID"])  # generated IDs are UUIDs


def test_well_formed_incoming_request_id_is_propagated(client: APIClient) -> None:
    response = client.get("/api/v1/health/", HTTP_X_REQUEST_ID="abc-12345-trace")

    assert response["X-Request-ID"] == "abc-12345-trace"


def test_malformed_incoming_request_id_is_replaced(client: APIClient) -> None:
    response = client.get("/api/v1/health/", HTTP_X_REQUEST_ID="<script>")

    assert response["X-Request-ID"] != "<script>"
    uuid.UUID(response["X-Request-ID"])


def test_unknown_route_returns_json_error_envelope(client: APIClient) -> None:
    response = client.get("/api/v1/does-not-exist/")

    assert response.status_code == 404
    body = response.json()
    assert body["error"]["code"] == "not_found"
    assert body["request_id"] == response["X-Request-ID"]


def test_health_rejects_unsupported_method(client: APIClient) -> None:
    response = client.post("/api/v1/health/", {}, format="json")

    assert response.status_code == 405
    assert response.json()["error"]["code"] == "method_not_allowed"
