"""Unit conversions. Internally: distances in miles, durations in seconds, times in UTC."""

from __future__ import annotations

METERS_PER_MILE = 1609.344
SECONDS_PER_HOUR = 3600.0


def meters_to_miles(meters: float) -> float:
    return meters / METERS_PER_MILE


def miles_to_meters(miles: float) -> float:
    return miles * METERS_PER_MILE


def seconds_to_hours(seconds: float) -> float:
    return seconds / SECONDS_PER_HOUR
