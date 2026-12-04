"""Domain and provider exceptions.

Each exception carries a stable machine-readable ``code`` and a message that is safe
to show to end users. The API layer maps exception types to HTTP status codes; nothing
here knows about HTTP.
"""

from __future__ import annotations


class TripAnalysisError(Exception):
    """Base class for all expected, user-reportable failures."""

    code = "analysis_error"
    default_message = "The trip could not be analyzed."

    def __init__(self, message: str | None = None, *, details: dict[str, object] | None = None):
        self.message = message or self.default_message
        self.details = details or {}
        super().__init__(self.message)


class NoRouteFoundError(TripAnalysisError):
    code = "no_route_found"
    default_message = "No drivable truck route was found between the selected locations."


class AnalysisTooLargeError(TripAnalysisError):
    code = "analysis_too_large"
    default_message = (
        "This trip needs more weather samples than one analysis allows. "
        "Choose a larger checkpoint interval."
    )


class ProviderError(TripAnalysisError):
    """An external provider failed. ``provider`` names it for logs and error details."""

    code = "provider_error"
    default_message = "An external data provider returned an unexpected response."

    def __init__(
        self,
        provider: str,
        message: str | None = None,
        *,
        details: dict[str, object] | None = None,
    ):
        self.provider = provider
        super().__init__(message, details={"provider": provider, **(details or {})})


class ProviderTimeoutError(ProviderError):
    code = "provider_timeout"
    default_message = "An external data provider did not respond in time. Please try again."


class ProviderRateLimitedError(ProviderError):
    code = "provider_rate_limited"
    default_message = "An external data provider is rate limiting requests. Please retry shortly."


class ProviderUnavailableError(ProviderError):
    code = "provider_unavailable"
    default_message = "An external data provider is currently unavailable. Please try again."


class ProviderConfigurationError(ProviderError):
    code = "provider_not_configured"
    default_message = "The service is not configured to reach a required data provider."
