"""Request validation. Every user input is validated here before reaching services."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from rest_framework import serializers

from apps.trips.domain.geo import haversine_miles
from apps.trips.domain.models import Coordinate
from apps.trips.domain.thresholds import (
    CHECKPOINT_INTERVALS_MILES,
    DEFAULT_CHECKPOINT_INTERVAL_MILES,
    MAX_LOAD_WEIGHT_LB,
)
from apps.trips.services.analysis_service import TripRequest

# Departure window (A-15): a little in the past (clock skew, form fill time) up to
# 7 days ahead, which keeps ETAs plus the 48 h slider inside Open-Meteo's 16-day horizon.
DEPARTURE_PAST_TOLERANCE = timedelta(hours=1)
DEPARTURE_MAX_AHEAD = timedelta(days=7)
MIN_TRIP_MILES = 0.5
MAX_LABEL_LENGTH = 200
GEOCODING_MIN_QUERY = 2
GEOCODING_MAX_QUERY = 200
GEOCODING_RESULT_LIMIT = 5


class PlaceInputSerializer(serializers.Serializer[dict[str, Any]]):
    lat = serializers.FloatField(min_value=-90.0, max_value=90.0)
    lon = serializers.FloatField(min_value=-180.0, max_value=180.0)
    # DRF's metaclass moves declared fields out of class attributes, so this does not
    # shadow Field.label at runtime; the stubs cannot express that.
    label = serializers.CharField(  # type: ignore[assignment]
        max_length=MAX_LABEL_LENGTH, trim_whitespace=True
    )


class AnalyzeTripRequestSerializer(serializers.Serializer[dict[str, Any]]):
    origin = PlaceInputSerializer()
    destination = PlaceInputSerializer()
    departure_time = serializers.CharField(
        help_text="ISO-8601 datetime with an explicit UTC offset, e.g. 2026-12-06T08:00:00-06:00"
    )
    load_weight_lb = serializers.FloatField(min_value=0.0, max_value=MAX_LOAD_WEIGHT_LB)
    checkpoint_interval_miles = serializers.ChoiceField(
        choices=list(CHECKPOINT_INTERVALS_MILES), default=DEFAULT_CHECKPOINT_INTERVAL_MILES
    )

    def _now(self) -> datetime:
        now = self.context.get("now")
        return now if isinstance(now, datetime) else datetime.now(UTC)

    def validate_departure_time(self, value: str) -> datetime:
        try:
            parsed = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError as exc:
            raise serializers.ValidationError("Enter a valid ISO-8601 date and time.") from exc
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            # A naive time is ambiguous for forecast matching; never assume a timezone.
            raise serializers.ValidationError(
                "Include a timezone offset, e.g. 2026-12-06T08:00:00-06:00."
            )
        departure = parsed.astimezone(UTC)
        now = self._now()
        if departure < now - DEPARTURE_PAST_TOLERANCE:
            raise serializers.ValidationError("Departure time cannot be in the past.")
        if departure > now + DEPARTURE_MAX_AHEAD:
            raise serializers.ValidationError(
                "Departure must be within 7 days: forecasts are not reliable beyond that."
            )
        return departure

    def validate_load_weight_lb(self, value: float) -> float:
        if value <= 0:
            raise serializers.ValidationError("Load weight must be greater than 0 lb.")
        return value

    def validate(self, attrs: dict[str, Any]) -> dict[str, Any]:
        origin = Coordinate(attrs["origin"]["lat"], attrs["origin"]["lon"])
        destination = Coordinate(attrs["destination"]["lat"], attrs["destination"]["lon"])
        if haversine_miles(origin, destination) < MIN_TRIP_MILES:
            raise serializers.ValidationError(
                {"destination": ["Destination must be different from the origin."]}
            )
        return attrs

    def to_trip_request(self) -> TripRequest:
        data = self.validated_data
        return TripRequest(
            origin=Coordinate(data["origin"]["lat"], data["origin"]["lon"]),
            origin_label=data["origin"]["label"],
            destination=Coordinate(data["destination"]["lat"], data["destination"]["lon"]),
            destination_label=data["destination"]["label"],
            departure=data["departure_time"],
            load_weight_lb=data["load_weight_lb"],
            interval_miles=int(data["checkpoint_interval_miles"]),
        )


class GeocodingQuerySerializer(serializers.Serializer[dict[str, Any]]):
    q = serializers.CharField(
        min_length=GEOCODING_MIN_QUERY, max_length=GEOCODING_MAX_QUERY, trim_whitespace=True
    )
