"""HTTP endpoints. Views stay thin: validate, delegate to services, serialize."""

from __future__ import annotations

from django.http import HttpRequest, JsonResponse
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle, ScopedRateThrottle
from rest_framework.views import APIView

from apps.trips.api.exceptions import error_body
from apps.trips.api.middleware import get_request_id
from apps.trips.api.presenters import present_analysis
from apps.trips.api.serializers import (
    GEOCODING_RESULT_LIMIT,
    AnalyzeTripRequestSerializer,
    GeocodingQuerySerializer,
)
from apps.trips.services import factory


class HealthView(APIView):
    """Liveness probe for the hosting platform and the frontend's wake-up ping."""

    throttle_classes: list[type] = []

    def get(self, request: Request) -> Response:
        return Response({"status": "ok"})


class AnalyzeTripView(APIView):
    throttle_classes = [AnonRateThrottle, ScopedRateThrottle]
    throttle_scope = "analysis"

    def post(self, request: Request) -> Response:
        serializer = AnalyzeTripRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        analysis = factory.get_analysis_service().analyze(serializer.to_trip_request())
        return Response(present_analysis(analysis, get_request_id()))


class GeocodingSearchView(APIView):
    throttle_classes = [AnonRateThrottle, ScopedRateThrottle]
    throttle_scope = "geocoding"

    def get(self, request: Request) -> Response:
        serializer = GeocodingQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        places = factory.get_geocoding_provider().search(
            serializer.validated_data["q"], GEOCODING_RESULT_LIMIT
        )
        return Response(
            {
                "results": [
                    {"label": p.label, "lat": p.coordinate.lat, "lon": p.coordinate.lon}
                    for p in places
                ]
            }
        )


def json_not_found(request: HttpRequest, exception: Exception | None = None) -> JsonResponse:
    body = error_body("not_found", "The requested resource does not exist.")
    return JsonResponse(body, status=404)


def json_server_error(request: HttpRequest) -> JsonResponse:
    return JsonResponse(error_body("internal_error", "An unexpected error occurred."), status=500)
