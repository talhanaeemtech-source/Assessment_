"""Request-ID propagation: every response, error body and log line carries the same ID."""

from __future__ import annotations

import logging
import re
import uuid
from collections.abc import Callable
from contextvars import ContextVar

from django.http import HttpRequest, HttpResponse

REQUEST_ID_HEADER = "X-Request-ID"
_INCOMING_ID_PATTERN = re.compile(r"^[A-Za-z0-9\-]{8,64}$")

_current_request_id: ContextVar[str] = ContextVar("request_id", default="-")


def get_request_id() -> str:
    """Return the ID of the request currently being handled ('-' outside a request)."""
    return _current_request_id.get()


class RequestIdMiddleware:
    """Accept a well-formed incoming X-Request-ID (e.g. from a proxy) or generate one."""

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        incoming = request.headers.get(REQUEST_ID_HEADER, "")
        request_id = incoming if _INCOMING_ID_PATTERN.match(incoming) else str(uuid.uuid4())
        token = _current_request_id.set(request_id)
        try:
            response = self.get_response(request)
        finally:
            _current_request_id.reset(token)
        response[REQUEST_ID_HEADER] = request_id
        return response


class RequestIdLogFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = get_request_id()
        return True
