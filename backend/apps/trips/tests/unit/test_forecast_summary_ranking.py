"""Forecast slot matching, risk-mile aggregation and route ranking."""

from datetime import UTC, datetime, timedelta

import pytest

from apps.trips.domain.enums import RecommendationStatus, RiskLevel
from apps.trips.domain.forecast import (
    HourlyForecast,
    ceil_hour,
    round_hour,
    sample_at,
)
from apps.trips.domain.ranking import RouteCandidate, rank_routes, recommend
from apps.trips.domain.summary import (
    RiskMilesReconciliationError,
    RouteRiskSummary,
    SegmentRisk,
    summarize,
)

T0 = datetime(2026, 12, 5, 10, 0, tzinfo=UTC)
L, M, H, S, NT, U = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
    RiskLevel.UNKNOWN,
)


def forecast(hours: int = 4, **overrides: tuple[float | None, ...]) -> HourlyForecast:
    """Hour h has wind = 10 + h, rain = h/100, showers = 0.01, snow = h/10, temp = 30 + h."""
    series: dict[str, tuple[float | None, ...]] = {
        "wind_mph": tuple(10.0 + h for h in range(hours)),
        "gust_mph": tuple(20.0 + h for h in range(hours)),
        "rain_in": tuple(h / 100 for h in range(hours)),
        "showers_in": tuple(0.01 for _ in range(hours)),
        "snowfall_in": tuple(h / 10 for h in range(hours)),
        "temperature_f": tuple(30.0 + h for h in range(hours)),
    }
    series.update(overrides)
    return HourlyForecast(times=tuple(T0 + timedelta(hours=h) for h in range(hours)), **series)


# --- slot helpers ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("minute", "ceil_h", "round_h"),
    [(0, 10, 10), (1, 11, 10), (29, 11, 10), (30, 11, 11), (59, 11, 11)],
)
def test_ceil_and_round_hour(minute, ceil_h, round_h):
    t = T0.replace(minute=minute)
    assert ceil_hour(t).hour == ceil_h
    assert round_hour(t).hour == round_h


# --- sample_at -------------------------------------------------------------------


def test_instant_vars_use_nearest_hour_and_accumulations_use_containing_hour():
    sample = sample_at(forecast(), T0 + timedelta(minutes=20))  # 10:20Z
    assert sample.instant_slot_time == T0  # wind at 10:00
    assert sample.accumulation_slot_time == T0 + timedelta(hours=1)  # rain over 10:00–11:00
    assert sample.wind_mph == 10.0
    assert sample.gust_mph == 20.0
    assert sample.temperature_f == 30.0
    assert sample.rain_in_per_hr == pytest.approx(0.01 + 0.01)  # rain + showers at 11:00
    assert sample.snow_in_per_hr == pytest.approx(0.1)
    assert sample.is_complete


def test_sample_converts_non_utc_input():
    from datetime import timezone

    local = (T0 + timedelta(hours=2)).astimezone(timezone(timedelta(hours=-6)))
    assert sample_at(forecast(), local).wind_mph == 12.0


def test_time_outside_forecast_window_is_missing_not_substituted():
    sample = sample_at(forecast(hours=2), T0 + timedelta(hours=5))
    assert sample.wind_mph is None
    assert sample.rain_in_per_hr is None
    assert sample.snow_in_per_hr is None
    assert not sample.is_complete


def test_null_values_stay_missing():
    f = forecast(hours=2, showers_in=(None, None), wind_mph=(None, 11.0))
    sample = sample_at(f, T0)
    assert sample.wind_mph is None
    assert sample.rain_in_per_hr is None  # rain present but showers missing → unknown


def test_mismatched_series_lengths_rejected():
    with pytest.raises(ValueError, match="same length"):
        forecast(hours=3, wind_mph=(1.0,))


def test_empty_forecast_returns_missing():
    assert sample_at(HourlyForecast.empty(), T0).wind_mph is None


# --- summarize ---------------------------------------------------------------------


def test_summary_risk_miles_and_weighted_average():
    summary = summarize(
        [SegmentRisk(10, L), SegmentRisk(20, H), SegmentRisk(5, S), SegmentRisk(5, U)],
        expected_total_miles=40,
    )
    assert summary.miles(L) == 10
    assert summary.miles(H) == 20
    assert summary.miles(S) == 5
    assert summary.unknown_miles == 5
    assert summary.miles(NT) == 0
    # (0*10 + 2*20 + 3*5) / 35 known miles
    assert summary.average_risk_score == pytest.approx(55 / 35)
    assert summary.max_level is S
    assert not summary.has_no_travel


def test_summary_all_unknown():
    summary = summarize([SegmentRisk(10, U)], expected_total_miles=10)
    assert summary.average_risk_score is None
    assert summary.max_level is U


def test_summary_reconciliation_guard():
    with pytest.raises(RiskMilesReconciliationError):
        summarize([SegmentRisk(10, L)], expected_total_miles=12)


def test_summary_rejects_negative_miles():
    with pytest.raises(ValueError, match="non-negative"):
        summarize([SegmentRisk(-1, L)], expected_total_miles=-1)


# --- ranking -----------------------------------------------------------------------


def make_summary(
    *, low=0.0, moderate=0.0, high=0.0, severe=0.0, no_travel=0.0, unknown=0.0
) -> RouteRiskSummary:
    segments = [
        SegmentRisk(low, L),
        SegmentRisk(moderate, M),
        SegmentRisk(high, H),
        SegmentRisk(severe, S),
        SegmentRisk(no_travel, NT),
        SegmentRisk(unknown, U),
    ]
    total = low + moderate + high + severe + no_travel + unknown
    return summarize([s for s in segments if s.miles > 0], expected_total_miles=total)


def candidate(route_id: str, order: int, hours: float, **miles: float) -> RouteCandidate:
    return RouteCandidate(
        route_id=route_id,
        label=f"Route {order + 1}",
        provider_order=order,
        duration_seconds=hours * 3600,
        summary=make_summary(**miles),
    )


def ids(candidates: list[RouteCandidate]) -> list[str]:
    return [c.route_id for c in candidates]


def test_rk1_fewest_severe_miles_beats_everything_below_it():
    a = candidate("a", 0, hours=5, low=90, severe=10)
    b = candidate("b", 1, hours=9, low=10, high=85, severe=5)
    assert ids(rank_routes([a, b])) == ["b", "a"]
    rec = recommend([a, b])
    assert rec.route_id == "b"
    assert rec.deciding_criterion == "severe_miles"
    assert "fewest Severe miles (5.0 mi vs 10.0 mi on Route 1)" in rec.reason


def test_rk2_fewest_high_miles_when_severe_ties():
    a = candidate("a", 0, hours=5, low=70, high=30)
    b = candidate("b", 1, hours=8, moderate=80, high=20)
    assert recommend([a, b]).route_id == "b"
    assert recommend([a, b]).deciding_criterion == "high_miles"


def test_rk3_lowest_average_risk_when_severe_and_high_tie():
    a = candidate("a", 0, hours=5, low=50, moderate=50)  # avg 0.5
    b = candidate("b", 1, hours=8, low=80, moderate=20)  # avg 0.2
    rec = recommend([a, b])
    assert rec.route_id == "b"
    assert rec.deciding_criterion == "average_risk"
    assert rec.status is RecommendationStatus.RECOMMENDED


def test_rk4_shortest_time_when_risk_ties():
    a = candidate("a", 0, hours=6, low=100)
    b = candidate("b", 1, hours=5, low=120)
    rec = recommend([a, b])
    assert rec.route_id == "b"
    assert rec.deciding_criterion == "duration"


def test_float_noise_below_resolution_does_not_decide():
    a = candidate("a", 0, hours=5, low=100, severe=10.0)
    b = candidate("b", 1, hours=4, low=100, severe=10.0 + 1e-9)
    assert recommend([a, b]).route_id == "b"  # severe tie → decided by duration


def test_full_tie_falls_back_to_provider_order():
    a = candidate("a", 0, hours=5, low=100)
    b = candidate("b", 1, hours=5, low=100)
    assert ids(rank_routes([b, a])) == ["a", "b"]


def test_ranking_is_independent_of_input_order():
    routes = [
        candidate("a", 0, hours=5, low=50, high=50),
        candidate("b", 1, hours=6, low=100),
        candidate("c", 2, hours=4, low=90, severe=10),
    ]
    assert ids(rank_routes(routes)) == ids(rank_routes(list(reversed(routes)))) == ["b", "a", "c"]


def test_no_travel_route_is_ineligible_even_if_it_would_rank_first():
    # By RK-1..4 alone, "a" wins (0 Severe vs 50). It has No Travel miles, so it is ineligible.
    a = candidate("a", 0, hours=5, low=99, no_travel=1)
    b = candidate("b", 1, hours=5, low=50, severe=50)
    rec = recommend([a, b])
    assert rec.route_id == "b"
    assert rec.ineligible_route_ids == ("a",)
    assert rec.ranked_route_ids == ("b", "a")
    assert rec.status is RecommendationStatus.RECOMMENDED_WITH_CAUTION
    assert "only route without No Travel" in rec.reason
    assert "Route 1 (1.0 No Travel mi)" in rec.reason


def test_no_travel_is_not_a_ranking_criterion_among_eligible_or_ineligible():
    # Among ineligible routes, order follows RK-1..4 only, not No Travel miles.
    a = candidate("a", 0, hours=5, low=50, no_travel=50)  # 0 severe
    b = candidate("b", 1, hours=5, low=89, severe=10, no_travel=1)
    assert ids(rank_routes([a, b])) == ["a", "b"]


def test_eligible_routes_ranked_by_exact_brief_order_with_ineligible_last():
    a = candidate("a", 0, hours=4, low=100, no_travel=0.5)
    b = candidate("b", 1, hours=6, low=80, high=20)
    c = candidate("c", 2, hours=5, low=90, high=10)
    rec = recommend([a, b, c])
    assert rec.ranked_route_ids == ("c", "b", "a")
    assert rec.route_id == "c"
    assert rec.deciding_criterion == "high_miles"
    assert "Excluded because of No Travel conditions: Route 1" in rec.reason


def test_all_routes_no_travel_means_no_safe_route():
    a = candidate("a", 0, hours=5, low=90, no_travel=10)
    b = candidate("b", 1, hours=5, low=95, no_travel=5)
    rec = recommend([a, b])
    assert rec.status is RecommendationStatus.NO_SAFE_ROUTE
    assert rec.route_id is None
    assert set(rec.ineligible_route_ids) == {"a", "b"}
    assert rec.reason.startswith("No safe route is available")
    assert "Route 1 (10.0 No Travel mi)" in rec.reason
    assert "Route 2 (5.0 No Travel mi)" in rec.reason


def test_unknown_average_sorts_after_known_average():
    a = candidate("a", 0, hours=1, unknown=100)
    b = candidate("b", 1, hours=9, moderate=100)
    rec = recommend([a, b])
    assert rec.route_id == "b"
    assert rec.deciding_criterion == "average_risk"


def test_unknown_miles_on_recommended_route_adds_caution():
    a = candidate("a", 0, hours=5, low=90, unknown=10)
    rec = recommend([a])
    assert rec.status is RecommendationStatus.RECOMMENDED_WITH_CAUTION
    assert rec.cautions == ("Forecast coverage is incomplete: risk is Unknown for 10.0 mi.",)


def test_high_or_severe_on_recommended_route_adds_caution():
    rec = recommend([candidate("a", 0, hours=5, low=90, high=10)])
    assert rec.status is RecommendationStatus.RECOMMENDED_WITH_CAUTION
    assert rec.cautions == ("The route still includes High or Severe risk segments.",)


def test_low_and_moderate_only_route_is_recommended_without_caution():
    rec = recommend([candidate("a", 0, hours=5, low=90, moderate=10)])
    assert rec.status is RecommendationStatus.RECOMMENDED
    assert rec.cautions == ()


def test_single_route_and_empty_input():
    single = recommend([candidate("a", 0, hours=5, low=100)])
    assert single.route_id == "a"
    assert single.deciding_criterion is None
    assert "only distinct route" in single.reason
    empty = recommend([])
    assert empty.status is RecommendationStatus.NO_SAFE_ROUTE
    assert empty.route_id is None
