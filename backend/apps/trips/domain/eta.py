"""Proportional ETA (A-14).

    eta = departure + duration × (cumulative_distance / total_distance)

This uses the routing provider's total duration, spread evenly over distance. It
ignores live traffic, stops and Hours-of-Service breaks, and the UI says so.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta


def ensure_aware(value: datetime) -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    return value


def proportional_eta(
    departure: datetime,
    total_duration_seconds: float,
    cumulative_miles: float,
    total_miles: float,
) -> datetime:
    """ETA in UTC at ``cumulative_miles`` along a route of ``total_miles``."""
    departure_utc = ensure_aware(departure).astimezone(UTC)
    if total_miles <= 0 or total_duration_seconds <= 0:
        return departure_utc
    fraction = min(1.0, max(0.0, cumulative_miles / total_miles))
    return departure_utc + timedelta(seconds=total_duration_seconds * fraction)
