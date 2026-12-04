"""Response contract (v1): converts domain results into stable JSON.

Units are in the field names (``_miles``, ``_mph``, ``_in_per_hr``, ``_f``). Times are
ISO-8601 UTC with a ``Z`` suffix. Coordinates are ``[lat, lon]`` arrays rounded to 5
decimals (~1 m).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from apps.trips.domain.enums import KNOWN_LEVELS, RiskLevel
from apps.trips.domain.geo import simplify
from apps.trips.domain.models import Coordinate
from apps.trips.domain.thresholds import FORECAST_SLIDER_HOURS
from apps.trips.domain.units import seconds_to_hours
from apps.trips.services.analysis_service import CheckpointResult, RouteAnalysis, TripAnalysis

API_VERSION = "v1"
# ~50 m display tolerance: visually lossless at route zoom levels, ~5–10x smaller payload.
DISPLAY_SIMPLIFY_TOLERANCE_DEG = 0.0005
COORD_DECIMALS = 5
# Heatmap levels are sent as integer codes (index into this list; null = unknown).
LEVEL_CODES: tuple[RiskLevel, ...] = KNOWN_LEVELS
_LEVEL_TO_CODE = {level: i for i, level in enumerate(LEVEL_CODES)}


def iso(t: datetime) -> str:
    """UTC, whole seconds, Z suffix (proportional ETAs carry no sub-second precision)."""
    return t.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _latlon(c: Coordinate) -> list[float]:
    return [round(c.lat, COORD_DECIMALS), round(c.lon, COORD_DECIMALS)]


def _round(value: float | None, digits: int = 2) -> float | None:
    return None if value is None else round(value, digits)


def _checkpoint(r: CheckpointResult) -> dict[str, Any]:
    w, risk, loc = r.weather, r.risk, r.location
    return {
        "index": loc.index,
        "position": _latlon(loc.coordinate),
        "distance_miles": round(loc.distance_miles, 2),
        "segment_miles": round(loc.segment_miles, 3),
        "is_origin": loc.is_origin,
        "is_destination": loc.is_destination,
        "eta": iso(r.eta),
        "forecast_time": iso(w.instant_slot_time),
        "precipitation_period_end": iso(w.accumulation_slot_time),
        "weather": {
            "wind_mph": _round(w.wind_mph, 1),
            "gust_mph": _round(w.gust_mph, 1),
            "rain_in_per_hr": _round(w.rain_in_per_hr, 3),
            "snow_in_per_hr": _round(w.snow_in_per_hr, 3),
            "temperature_f": _round(w.temperature_f, 1),
        },
        "risk": {
            "wind": risk.wind.value,
            "wind_before_load_rules": risk.wind_base.value,
            "rain": risk.rain.value,
            "snow": risk.snow.value,
            "overall": risk.overall.value,
            "driving_hazard": risk.driving_hazard.value if risk.driving_hazard else None,
            "load_rule_applied": risk.applied_load_rule,
            "data_complete": risk.data_complete,
        },
    }


def _route(ra: RouteAnalysis) -> dict[str, Any]:
    s = ra.summary
    return {
        "id": ra.route.id,
        "label": ra.label,
        "rank": ra.rank,
        "source": ra.route.source.value,
        "provider": ra.route.provider,
        "is_eligible": ra.is_eligible,
        "distance_miles": round(ra.route.distance_miles, 2),
        "duration_hours": round(seconds_to_hours(ra.route.duration_seconds), 3),
        "geometry": [
            _latlon(c) for c in simplify(ra.route.geometry, DISPLAY_SIMPLIFY_TOLERANCE_DEG)
        ],
        "summary": {
            "miles_by_level": {level.value: round(s.miles(level), 2) for level in RiskLevel},
            "average_risk_score": _round(s.average_risk_score, 3),
            "max_level": s.max_level.value,
            "has_no_travel": s.has_no_travel,
            "unknown_miles": round(s.unknown_miles, 2),
            "checkpoint_count": len(ra.checkpoints),
            "incomplete_checkpoint_count": sum(
                1 for c in ra.checkpoints if not c.risk.data_complete
            ),
        },
        "checkpoints": [_checkpoint(c) for c in ra.checkpoints],
        "warnings": list(ra.route.warnings),
    }


def present_analysis(analysis: TripAnalysis, request_id: str) -> dict[str, Any]:
    req, rec = analysis.request, analysis.recommendation
    return {
        "api_version": API_VERSION,
        "request_id": request_id,
        "status": analysis.status.value,
        "input": {
            "origin": {"label": req.origin_label, "position": _latlon(req.origin)},
            "destination": {"label": req.destination_label, "position": _latlon(req.destination)},
            "departure_time": iso(req.departure),
            "load_weight_lb": req.load_weight_lb,
            "checkpoint_interval_miles": req.interval_miles,
        },
        "routing": {"strategy": analysis.routing_strategy, "route_count": len(analysis.routes)},
        "forecast": {
            "window_start": iso(analysis.forecast_window_start),
            "window_end": iso(analysis.forecast_window_end),
            "slider_hours": FORECAST_SLIDER_HOURS,
        },
        "recommendation": {
            "status": rec.status.value,
            "route_id": rec.route_id,
            "deciding_criterion": rec.deciding_criterion,
            "reason": rec.reason,
            "cautions": list(rec.cautions),
            "ranked_route_ids": list(rec.ranked_route_ids),
            "ineligible_route_ids": list(rec.ineligible_route_ids),
        },
        "routes": sorted((_route(r) for r in analysis.routes), key=lambda r: r["rank"]),
        "heatmap": {
            "start_time": iso(analysis.heatmap_start),
            "step_hours": 1,
            "level_codes": [level.value for level in LEVEL_CODES],
            "points": [
                {
                    "position": _latlon(p.coordinate),
                    "levels": [_LEVEL_TO_CODE.get(level) for level in p.levels],
                }
                for p in analysis.heatmap_points
            ],
        },
        "warnings": list(analysis.warnings),
        "limitations": [
            "ETAs are proportional to distance over the routing provider's total duration; "
            "traffic, stops and Hours-of-Service breaks are not modelled.",
            "Weather is an hourly forecast for the model grid cell nearest each point.",
            "Wind risk uses sustained 10 m wind speed; gusts are shown for reference only.",
        ],
    }
