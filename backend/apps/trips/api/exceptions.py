"""One error envelope for every failure: ``{"error": {...}, "request_id": "..."}``.

Internal exception text never reaches the client. Unexpected exceptions are logged
with a traceback and returned as a generic 500.
"""

from __future__ import annotations

import logging
from typing import Any

from rest_framework import status
from rest_framework.exceptions import APIException, Throttled, ValidationError
from rest_framework.response import Response
from rest_framework.views import exception_handler as drf_exception_handler

from apps.trips.api.middleware import get_request_id
from apps.trips.domain.exceptions import (
    AnalysisTooLargeError,
    NoRouteFoundError,
    ProviderConfigurationError,
    ProviderError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
    TripAnalysisError,
)

logger = logging.getLogger(__name__)

# Most specific first: the first isinstance match wins.
_DOMAIN_STATUS: tuple[tuple[type[TripAnalysisError], int], ...] = (
    (NoRouteFoundError, status.HTTP_422_UNPROCESSABLE_ENTITY),
    (AnalysisTooLargeError, status.HTTP_422_UNPROCESSABLE_ENTITY),
    (ProviderTimeoutError, status.HTTP_504_GATEWAY_TIMEOUT),
    (ProviderRateLimitedError, status.HTTP_503_SERVICE_UNAVAILABLE),
    (ProviderUnavailableError, status.HTTP_503_SERVICE_UNAVAILABLE),
    (ProviderConfigurationError, status.HTTP_503_SERVICE_UNAVAILABLE),
    (ProviderError, status.HTTP_502_BAD_GATEWAY),
    (TripAnalysisError, status.HTTP_422_UNPROCESSABLE_ENTITY),
)


def error_body(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "error": {"code": code, "message": message, "details": details or {}},
        "request_id": get_request_id(),
    }


def _status_for(exc: TripAnalysisError) -> int:
    for exc_type, http_status in _DOMAIN_STATUS:
        if isinstance(exc, exc_type):
            return http_status
    return status.HTTP_422_UNPROCESSABLE_ENTITY  # pragma: no cover - TripAnalysisError is last


def api_exception_handler(exc: Exception, context: dict[str, Any]) -> Response:
    if isinstance(exc, TripAnalysisError):
        http_status = _status_for(exc)
        log = logger.warning if http_status < 500 else logger.error
        log("analysis failed: code=%s details=%s", exc.code, exc.details)
        return Response(error_body(exc.code, exc.message, exc.details), status=http_status)

    response = drf_exception_handler(exc, context)
    if response is None:
        logger.exception("unhandled exception")
        return Response(
            error_body("internal_error", "An unexpected error occurred."),
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    if isinstance(exc, ValidationError):
        response.data = error_body(
            "validation_error", "The request contains invalid fields.", {"fields": exc.detail}
        )
    elif isinstance(exc, Throttled):
        response.data = error_body(
            "rate_limited",
            "Too many requests. Please wait before trying again.",
            # DRF sets ``wait`` on Throttled; the type stubs omit it.
            {"retry_after_seconds": getattr(exc, "wait", None)},
        )
    elif isinstance(exc, APIException):
        codes = exc.get_codes()
        code = codes if isinstance(codes, str) else "request_error"
        response.data = error_body(code, str(exc.detail))
    return response
