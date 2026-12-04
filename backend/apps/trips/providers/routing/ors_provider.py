"""OpenRouteService `driving-hgv` adapter with the approved alternatives method.

See docs/ASSUMPTIONS_AND_LIMITATIONS.md §2. Every returned route is a genuine ORS
response. Geometry is never constructed or interpolated here.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

import httpx

from apps.trips.domain.enums import RouteSource
from apps.trips.domain.exceptions import (
    NoRouteFoundError,
    ProviderConfigurationError,
    ProviderError,
)
from apps.trips.domain.geo import (
    cumulative_miles,
    dedupe_consecutive,
    haversine_miles,
    initial_bearing,
    offset_point,
    point_at_distance,
)
from apps.trips.domain.models import Coordinate, InvalidCoordinateError, Route
from apps.trips.domain.route_similarity import overlap_fraction
from apps.trips.domain.units import meters_to_miles
from apps.trips.providers.http import UpstreamHTTPError, send_json
from apps.trips.providers.routing.base import RouteSet

logger = logging.getLogger(__name__)

PROVIDER = "openrouteservice"
PROFILE = "driving-hgv"

# ORS public API limit for alternative_routes (https://openrouteservice.org/restrictions/).
NATIVE_ALTERNATIVES_MAX_KM = 100.0
NATIVE_ALTERNATIVES_TARGET = 3
MILES_PER_KM = 0.621371

# Via-point method (ASSUMPTIONS §2).
VIA_OFFSET_FRACTION = 0.12
VIA_OFFSET_MIN_MILES = 8.0
VIA_OFFSET_MAX_MILES = 50.0
MAX_DETOUR_RATIO = 1.5
DUPLICATE_OVERLAP_THRESHOLD = 0.85
MAX_ROUTES = 3

# Snapping radii (metres). Origin/destination come from a geocoder and sit near roads; a
# via point is an arbitrary offset location, so it gets a wider radius.
ENDPOINT_SNAP_RADIUS_M = 2_000
VIA_SNAP_RADIUS_M = 15_000

# ORS error codes that mean "no route between these points".
ORS_NO_ROUTE_CODES = frozenset({2009, 2010})
ORS_LIMIT_EXCEEDED_CODE = 2004


class _Unroutable:
    """Sentinel: ORS found no road near a via point (worth retrying with a smaller offset)."""


UNROUTABLE = _Unroutable()


@dataclass(frozen=True, slots=True)
class _ParsedRoute:
    geometry: tuple[Coordinate, ...]
    distance_miles: float
    duration_seconds: float
    warnings: tuple[str, ...]


def _ors_error_code(payload: Any) -> int | None:
    if isinstance(payload, dict):
        error = payload.get("error")
        if isinstance(error, dict) and isinstance(error.get("code"), int):
            return int(error["code"])
    return None


def _parse_feature(feature: Any) -> _ParsedRoute | None:
    """Normalize one GeoJSON feature. Returns None if it is unusable (logged)."""
    try:
        coordinates = feature["geometry"]["coordinates"]
        summary = feature["properties"]["summary"]
        distance_m = float(summary["distance"])
        duration_s = float(summary["duration"])
        geometry = tuple(Coordinate(float(c[1]), float(c[0])) for c in coordinates)
    except (KeyError, TypeError, ValueError, IndexError, InvalidCoordinateError) as exc:
        logger.warning("discarding malformed ORS feature: %s", type(exc).__name__)
        return None

    if len(dedupe_consecutive(geometry)) < 2 or distance_m <= 0 or duration_s <= 0:
        logger.warning("discarding degenerate ORS route (distance=%s)", distance_m)
        return None

    raw_warnings = feature.get("properties", {}).get("warnings") or []
    warnings = tuple(
        str(w.get("message")) for w in raw_warnings if isinstance(w, dict) and w.get("message")
    )
    return _ParsedRoute(geometry, meters_to_miles(distance_m), duration_s, warnings)


def via_offsets(distance_miles: float) -> tuple[float, float]:
    """First-choice offset and a halved retry offset, used when no road is near the first."""
    offset = min(
        VIA_OFFSET_MAX_MILES, max(VIA_OFFSET_MIN_MILES, distance_miles * VIA_OFFSET_FRACTION)
    )
    return offset, max(VIA_OFFSET_MIN_MILES / 2, offset / 2)


def via_point(
    primary: tuple[Coordinate, ...], side_degrees: float, offset_miles: float
) -> Coordinate:
    """Offset from the primary route's halfway point, perpendicular to the origin→destination
    bearing. ``side_degrees`` is -90 for left and +90 for right."""
    points = dedupe_consecutive(primary)
    cumulative = cumulative_miles(points)
    midpoint = point_at_distance(points, cumulative, cumulative[-1] / 2)
    bearing = initial_bearing(points[0], points[-1])
    return offset_point(midpoint, (bearing + side_degrees) % 360, offset_miles)


class OrsRoutingProvider:
    def __init__(self, *, api_key: str, base_url: str, client: httpx.Client) -> None:
        self._api_key = api_key
        self._url = f"{base_url.rstrip('/')}/openrouteservice/v2/directions/{PROFILE}/geojson"
        self._client = client

    # --- HTTP ---------------------------------------------------------------------------

    def _post(self, body: dict[str, Any]) -> list[Any]:
        payload = send_json(
            PROVIDER,
            lambda: self._client.post(
                self._url,
                json=body,
                # Key in a header, never in the URL, so it cannot leak through logged URLs.
                headers={
                    "Authorization": self._api_key,
                    # The GeoJSON endpoint answers 406 unless geo+json is acceptable.
                    "Accept": "application/geo+json, application/json",
                },
            ),
        )
        features = payload.get("features") if isinstance(payload, dict) else None
        if not isinstance(features, list):
            raise ProviderError(PROVIDER, details={"reason": "missing_features"})
        return features

    @staticmethod
    def _body(points: list[Coordinate], radii: list[int], **extra: Any) -> dict[str, Any]:
        return {
            "coordinates": [[p.lon, p.lat] for p in points],
            "radiuses": radii,
            "instructions": False,
            "elevation": False,
            "preference": "recommended",
            "units": "m",
            **extra,
        }

    # --- strategies -----------------------------------------------------------------------

    def get_routes(self, origin: Coordinate, destination: Coordinate) -> RouteSet:
        if not self._api_key:
            raise ProviderConfigurationError(PROVIDER)

        straight_km = haversine_miles(origin, destination) / MILES_PER_KM
        if straight_km <= NATIVE_ALTERNATIVES_MAX_KM:
            native = self._try_native(origin, destination)
            if native is not None:
                return native
        return self._via_point_routes(origin, destination)

    def _try_native(self, origin: Coordinate, destination: Coordinate) -> RouteSet | None:
        body = self._body(
            [origin, destination],
            [ENDPOINT_SNAP_RADIUS_M] * 2,
            alternative_routes={
                "target_count": NATIVE_ALTERNATIVES_TARGET,
                "share_factor": 0.6,
                "weight_factor": 1.4,
            },
        )
        try:
            features = self._post(body)
        except UpstreamHTTPError as exc:
            code = _ors_error_code(exc.payload)
            if code in ORS_NO_ROUTE_CODES:
                raise NoRouteFoundError() from exc
            # The road distance exceeded the alternatives limit (or ORS rejected the
            # option): fall back to the via-point method.
            logger.info("ORS native alternatives rejected (code=%s); using via points", code)
            return None

        parsed = [r for r in (_parse_feature(f) for f in features) if r is not None]
        if not parsed:
            raise NoRouteFoundError()
        accepted: list[tuple[_ParsedRoute, RouteSource]] = []
        warnings: list[str] = []
        for i, candidate in enumerate(parsed):
            source = RouteSource.PRIMARY if not accepted else RouteSource.NATIVE_ALTERNATIVE
            if accepted and self._is_duplicate(candidate, [a for a, _ in accepted]):
                warnings.append(
                    f"Alternative {i} from the routing provider duplicated another route."
                )
                continue
            accepted.append((candidate, source))
        return self._build("native_alternatives", accepted, warnings)

    def _request_primary(self, origin: Coordinate, destination: Coordinate) -> _ParsedRoute:
        try:
            features = self._post(self._body([origin, destination], [ENDPOINT_SNAP_RADIUS_M] * 2))
        except UpstreamHTTPError as exc:
            code = _ors_error_code(exc.payload)
            if code in ORS_NO_ROUTE_CODES or exc.status_code == 404:
                raise NoRouteFoundError() from exc
            if code == ORS_LIMIT_EXCEEDED_CODE:
                raise NoRouteFoundError(
                    "This trip exceeds the routing provider's maximum route length."
                ) from exc
            raise ProviderError(
                PROVIDER, details={"status": exc.status_code, "code": code}
            ) from exc
        parsed = _parse_feature(features[0]) if features else None
        if parsed is None:
            raise NoRouteFoundError()
        return parsed

    def _request_via(
        self, origin: Coordinate, via: Coordinate, destination: Coordinate
    ) -> _ParsedRoute | _Unroutable | None:
        body = self._body(
            [origin, via, destination],
            [ENDPOINT_SNAP_RADIUS_M, VIA_SNAP_RADIUS_M, ENDPOINT_SNAP_RADIUS_M],
        )
        # `continue_straight` is deliberately not sent. Measured live (2026-12-05), it
        # disables ORS's fast algorithm: 34 s vs 0.4 s for the same request. Out-and-back
        # spurs to the via point are caught by the overlap and detour checks instead.
        try:
            features = self._post(body)
        except UpstreamHTTPError as exc:
            code = _ors_error_code(exc.payload)
            logger.info("via-point request rejected (code=%s)", code)
            return UNROUTABLE if code in ORS_NO_ROUTE_CODES else None
        except ProviderError as exc:
            # Soft failure: a via route is optional. The primary route has already succeeded.
            logger.warning("via-point request failed: %s", exc.code)
            return None
        return _parse_feature(features[0]) if features else None

    def _via_point_routes(self, origin: Coordinate, destination: Coordinate) -> RouteSet:
        primary = self._request_primary(origin, destination)
        accepted: list[tuple[_ParsedRoute, RouteSource]] = [(primary, RouteSource.PRIMARY)]
        warnings: list[str] = []

        for side, side_degrees in (("left", -90.0), ("right", 90.0)):
            candidate: _ParsedRoute | _Unroutable | None = None
            # Retry closer to the route only when no road was near the via point (e.g.
            # desert or water). Timeouts and other failures are not retried here.
            for offset in via_offsets(primary.distance_miles):
                via = via_point(primary.geometry, side_degrees, offset)
                candidate = self._request_via(origin, via, destination)
                if not isinstance(candidate, _Unroutable):
                    break
            if candidate is None or isinstance(candidate, _Unroutable):
                warnings.append(f"The {side}-side alternative could not be routed.")
            elif candidate.distance_miles > primary.distance_miles * MAX_DETOUR_RATIO:
                warnings.append(
                    f"The {side}-side alternative was an excessive detour and was skipped."
                )
            elif self._is_duplicate(candidate, [a for a, _ in accepted]):
                warnings.append(f"The {side}-side alternative duplicated an existing route.")
            else:
                accepted.append((candidate, RouteSource.VIA_POINT_ALTERNATIVE))
        return self._build("via_points", accepted, warnings)

    # --- helpers ----------------------------------------------------------------------------

    @staticmethod
    def _is_duplicate(candidate: _ParsedRoute, accepted: list[_ParsedRoute]) -> bool:
        return any(
            overlap_fraction(candidate.geometry, existing.geometry) >= DUPLICATE_OVERLAP_THRESHOLD
            for existing in accepted
        )

    @staticmethod
    def _build(
        strategy: str, accepted: list[tuple[_ParsedRoute, RouteSource]], warnings: list[str]
    ) -> RouteSet:
        accepted = accepted[:MAX_ROUTES]
        routes = tuple(
            Route(
                id=f"route-{i + 1}",
                geometry=parsed.geometry,
                distance_miles=parsed.distance_miles,
                duration_seconds=parsed.duration_seconds,
                provider=PROVIDER,
                source=source,
                warnings=parsed.warnings,
            )
            for i, (parsed, source) in enumerate(accepted)
        )
        if len(routes) < MAX_ROUTES:
            warnings.append(
                f"Only {len(routes)} distinct route{'s' if len(routes) != 1 else ''} could be "
                f"found for this trip (up to {MAX_ROUTES} are requested)."
            )
        return RouteSet(routes=routes, strategy=strategy, warnings=tuple(warnings))
