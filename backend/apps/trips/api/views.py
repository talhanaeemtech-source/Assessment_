"""HTTP endpoints. Views stay thin: validate, delegate to services, serialize."""

from __future__ import annotations

from django.http import HttpRequest, JsonResponse
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.trips.api.exceptions import error_body


class HealthView(APIView):
    """Liveness probe for the hosting platform and the frontend's wake-up ping."""

    throttle_classes: list[type] = []

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


def json_not_found(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    body = error_body("not_found", "The requested resource does not exist.")
    return JsonResponse(body, status=404)


def json_server_error(request: HttpRequest) -> JsonResponse:
    return JsonResponse(error_body("internal_error", "An unexpected error occurred."), status=500)
