"""Shared HTTP behaviour for provider clients: timeouts, one bounded retry and error mapping.

Every provider failure becomes a typed ProviderError. Raw HTTPX exceptions, upstream
bodies and URLs (which may carry query strings) never reach clients or logs.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

import httpx
from django.conf import settings

from apps.trips.domain.exceptions import (
    ProviderError,
    ProviderRateLimitedError,
    ProviderTimeoutError,
    ProviderUnavailableError,
)

logger = logging.getLogger(__name__)

RETRYABLE_STATUS = frozenset({502, 503, 504})
MAX_ATTEMPTS = 2  # the original request + one retry, only for transient failures


def build_client() -> httpx.Client:
    timeout = httpx.Timeout(
        settings.HTTP_READ_TIMEOUT_SECONDS, connect=settings.HTTP_CONNECT_TIMEOUT_SECONDS
    )
    return httpx.Client(
        timeout=timeout,
        headers={"User-Agent": "weather-aware-truck-routing/1.0", "Accept": "application/json"},
        follow_redirects=False,
    )


class UpstreamHTTPError(Exception):
    """A non-success response that the caller may want to inspect (e.g. ORS error codes)."""

    def __init__(self, status_code: int, payload: Any) -> None:
        super().__init__(f"upstream status {status_code}")
        self.status_code = status_code
        self.payload = payload


def _json_or_none(response: httpx.Response) -> Any:
    try:
        return response.json()
    except ValueError:
        return None


def send_json(provider: str, send: Callable[[], httpx.Response]) -> Any:
    """Run ``send`` and return the decoded JSON body.

    Raises:
        ProviderTimeoutError / ProviderUnavailableError / ProviderRateLimitedError for
        transport or availability problems (after one retry where that is safe).
        UpstreamHTTPError for other 4xx responses, so the adapter can interpret them.
        ProviderError for a success response that is not JSON.
    """
    for attempt in range(1, MAX_ATTEMPTS + 1):
        last_attempt = attempt == MAX_ATTEMPTS
        try:
            response = send()
        except httpx.TimeoutException as exc:
            logger.warning("%s timeout (attempt %d): %s", provider, attempt, type(exc).__name__)
            if last_attempt:
                raise ProviderTimeoutError(provider) from exc
            continue
        except httpx.TransportError as exc:
            logger.warning(
                "%s transport error (attempt %d): %s", provider, attempt, type(exc).__name__
            )
            if last_attempt:
                raise ProviderUnavailableError(provider) from exc
            continue

        if response.status_code == 429:
            raise ProviderRateLimitedError(provider)
        if response.status_code in RETRYABLE_STATUS or response.status_code >= 500:
            logger.warning("%s returned %d (attempt %d)", provider, response.status_code, attempt)
            if response.status_code in RETRYABLE_STATUS and not last_attempt:
                continue
            raise ProviderUnavailableError(provider, details={"status": response.status_code})
        if response.status_code in (401, 403):
            logger.error("%s rejected credentials (status %d)", provider, response.status_code)
            raise ProviderError(provider, details={"status": response.status_code})
        if response.status_code >= 400:
            raise UpstreamHTTPError(response.status_code, _json_or_none(response))

        payload = _json_or_none(response)
        if payload is None:
            raise ProviderError(provider, details={"reason": "non_json_response"})
        return payload

    raise ProviderUnavailableError(provider)  # pragma: no cover - loop always returns/raises
