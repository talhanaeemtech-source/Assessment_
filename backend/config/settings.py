"""Django settings for the Weather-Aware Truck Routing API.

All environment-specific values come from environment variables. The application is
stateless: there is no database, no sessions and no authentication.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _env_bool(name: str, default: bool) -> bool:
    raw = os.environ.get(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: str = "") -> list[str]:
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


def _env_float(name: str, default: float) -> float:
    raw = os.environ.get(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError as exc:
        raise ImproperlyConfigured(f"{name} must be a number") from exc


DEBUG = _env_bool("DJANGO_DEBUG", default=False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured("DJANGO_SECRET_KEY must be set when DJANGO_DEBUG is false")
    SECRET_KEY = "insecure-development-only-key"  # noqa: S105 - only used with DEBUG=True

ALLOWED_HOSTS = _env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1" if DEBUG else "")
# Render sets this to the service's own hostname (e.g. my-api.onrender.com).
_render_host = os.environ.get("RENDER_EXTERNAL_HOSTNAME", "").strip()
if _render_host and _render_host not in ALLOWED_HOSTS:
    ALLOWED_HOSTS.append(_render_host)

INSTALLED_APPS = [
    "corsheaders",
    "rest_framework",
    "apps.trips",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.trips.api.middleware.RequestIdMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

# Stateless service: deliberately no database.
DATABASES: dict[str, dict[str, str]] = {}

TEMPLATES: list[dict[str, object]] = []

CACHES = {
    # Only used by DRF throttling. Per-process memory is acceptable for a single instance.
    "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"},
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True


DATA_UPLOAD_MAX_MEMORY_SIZE = 64 * 1024  # analysis requests are tiny

# --- CORS -------------------------------------------------------------------
_HTTPS_ORIGIN = re.compile(r"^https://[a-z0-9.-]+(:\d+)?$")
_DEV_ORIGIN = re.compile(r"^https?://(localhost|127\.0\.0\.1)(:\d+)?$")


def validate_cors_origins(origins: list[str], *, debug: bool) -> list[str]:
    """Exact origins only: no wildcards, paths or trailing slashes; HTTPS in production."""
    for origin in origins:
        allowed = _HTTPS_ORIGIN.match(origin) or (debug and _DEV_ORIGIN.match(origin))
        if not allowed:
            raise ImproperlyConfigured(
                f"CORS_ALLOWED_ORIGINS entry {origin!r} must be an exact origin such as "
                "https://your-site.netlify.app (https, no path, no wildcard)"
            )
    return origins


CORS_ALLOWED_ORIGINS = validate_cors_origins(
    _env_list(
        "CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173" if DEBUG else ""
    ),
    debug=DEBUG,
)
# Never reflect arbitrary origins, and no cookies or credentials cross origins.
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOW_CREDENTIALS = False
CORS_ALLOW_METHODS = ["GET", "POST", "OPTIONS"]
CORS_EXPOSE_HEADERS = ["X-Request-ID"]

# --- Security (production) --------------------------------------------------
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = _env_bool("DJANGO_SECURE_SSL_REDIRECT", default=True)
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_CONTENT_TYPE_NOSNIFF = True
    SECURE_REFERRER_POLICY = "same-origin"
    X_FRAME_OPTIONS = "DENY"
    # Health checks from the hosting platform arrive over plain HTTP internally.
    SECURE_REDIRECT_EXEMPT = [r"^api/v1/health/$"]

SILENCED_SYSTEM_CHECKS = [
    # No cookies, sessions or authentication exist, so there is nothing for CSRF to protect.
    "security.W003",
    # The API is served on a hosting-platform subdomain we do not control, so we cannot
    # commit every sibling subdomain to HSTS or to the browser preload list.
    "security.W005",
    "security.W021",
]

# --- Django REST framework --------------------------------------------------
REST_FRAMEWORK = {
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "UNAUTHENTICATED_USER": None,
    "EXCEPTION_HANDLER": "apps.trips.api.exceptions.api_exception_handler",
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {
        "anon": os.environ.get("THROTTLE_ANON", "120/minute"),
        "analysis": os.environ.get("THROTTLE_ANALYSIS", "10/minute"),
        "geocoding": os.environ.get("THROTTLE_GEOCODING", "60/minute"),
    },
}

# --- External providers -----------------------------------------------------
ORS_API_KEY = os.environ.get("ORS_API_KEY", "")
# api.openrouteservice.org was retired on 2026-11-24 in favour of api.heigit.org (same keys).
ORS_BASE_URL = os.environ.get("ORS_BASE_URL", "https://api.heigit.org")
OPEN_METEO_BASE_URL = os.environ.get("OPEN_METEO_BASE_URL", "https://api.open-meteo.com")
# Geocoding results are limited to these ISO country codes (blank = worldwide).
GEOCODING_COUNTRIES = os.environ.get("GEOCODING_COUNTRIES", "US,CA")
HTTP_CONNECT_TIMEOUT_SECONDS = _env_float("HTTP_CONNECT_TIMEOUT_SECONDS", 5.0)
HTTP_READ_TIMEOUT_SECONDS = _env_float("HTTP_READ_TIMEOUT_SECONDS", 20.0)

# --- Logging ------------------------------------------------------------------
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "filters": {"request_id": {"()": "apps.trips.api.middleware.RequestIdLogFilter"}},
    "formatters": {
        "plain": {"format": "%(asctime)s %(levelname)s %(name)s [%(request_id)s] %(message)s"},
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "plain",
            "filters": ["request_id"],
        },
    },
    "root": {"handlers": ["console"], "level": os.environ.get("LOG_LEVEL", "INFO")},
    # httpx logs full URLs at INFO; keep it quiet so query strings never reach logs.
    "loggers": {"httpx": {"level": "WARNING"}, "httpcore": {"level": "WARNING"}},
}
