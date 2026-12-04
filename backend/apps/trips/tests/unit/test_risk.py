"""Risk classification: every boundary in the brief's table and every load rule."""

import math

import pytest

from apps.trips.domain.enums import Hazard, RiskLevel
from apps.trips.domain.risk import (
    apply_load_rules,
    assess,
    classify_rain,
    classify_snow,
    classify_wind,
    max_level,
)

L, M, H, S, NT, U = (
    RiskLevel.LOW,
    RiskLevel.MODERATE,
    RiskLevel.HIGH,
    RiskLevel.SEVERE,
    RiskLevel.NO_TRAVEL,
    RiskLevel.UNKNOWN,
)


@pytest.mark.parametrize(
    ("mph", "expected"),
    [
        (0.0, L),
        (24.9, L),
        (24.999, L),
        (25.0, M),  # "25–34"
        (34.0, M),
        (34.6, M),  # gap between integer bands → lower band (A-1)
        (35.0, H),  # "35–44"
        (44.9, H),
        (45.0, S),  # "45–54"
        (54.99, S),
        (55.0, NT),  # "≥55 mph"
        (120.0, NT),
    ],
)
def test_wind_thresholds(mph, expected):
    assert classify_wind(mph) is expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0.0, L),
        (0.099, L),  # "<0.10"
        (0.10, M),  # "0.10–0.25"
        (0.249, M),
        (0.25, H),  # shared edge → more severe band (A-1)
        (0.499, H),
        (0.50, S),  # shared edge → more severe band
        (0.99, S),
        (1.00, S),  # ">1.00" is No Travel, so exactly 1.00 is Severe
        (1.001, NT),
        (3.0, NT),
    ],
)
def test_rain_thresholds(rate, expected):
    assert classify_rain(rate) is expected


@pytest.mark.parametrize(
    ("rate", "expected"),
    [
        (0.0, L),
        (0.49, L),  # "<0.5"
        (0.5, M),
        (0.99, M),
        (1.0, H),  # shared edge → more severe band
        (1.99, H),
        (2.0, S),  # shared edge → more severe band
        (3.0, S),  # ">3.0" is No Travel, so exactly 3.0 is Severe
        (3.01, NT),
    ],
)
def test_snow_thresholds(rate, expected):
    assert classify_snow(rate) is expected


@pytest.mark.parametrize("bad", [None, math.nan, math.inf, -0.01])
@pytest.mark.parametrize("classifier", [classify_wind, classify_rain, classify_snow])
def test_missing_or_invalid_measurements_are_unknown_not_safe(classifier, bad):
    assert classifier(bad) is U


# --- Load rules -------------------------------------------------------------


@pytest.mark.parametrize("weight", [0.0, 1.0, 30_000.0, 80_000.0])
def test_lr1_no_travel_at_55_mph_for_any_load(weight):
    result = assess(wind_mph=55.0, rain_in_per_hr=0, snow_in_per_hr=0, load_weight_lb=weight)
    assert result.wind is NT
    assert result.overall is NT


@pytest.mark.parametrize(
    ("mph", "weight", "expected", "rule"),
    [
        # LR-2: 45–54 mph + >30,000 lb → No Travel
        (45.0, 30_000.0, S, None),  # exactly 30,000 is not "> 30,000"
        (45.0, 30_000.01, NT, "LR-2"),
        (54.9, 45_000.0, NT, "LR-2"),
        # LR-3: 35–44 mph + >40,000 lb → Severe
        (35.0, 40_000.0, H, None),  # exactly 40,000 is not "> 40,000"
        (35.0, 40_000.01, S, "LR-3"),
        (44.9, 80_000.0, S, "LR-3"),
        (40.0, 35_000.0, H, None),  # 30,001–40,000 lb in 35–44 mph stays High (A-3)
        # Bands without a load rule are never adjusted
        (34.9, 80_000.0, M, None),
        (10.0, 80_000.0, L, None),
    ],
)
def test_load_rules(mph, weight, expected, rule):
    level, applied = apply_load_rules(classify_wind(mph), weight)
    assert level is expected
    assert applied == rule


def test_load_rule_reported_in_assessment():
    result = assess(wind_mph=50.0, rain_in_per_hr=0, snow_in_per_hr=0, load_weight_lb=35_000)
    assert result.wind_base is S
    assert result.wind is NT
    assert result.load_adjusted
    assert result.applied_load_rule == "LR-2"


def test_load_rules_never_apply_to_unknown_wind():
    assert apply_load_rules(U, 80_000.0) == (U, None)


# --- Overall level ----------------------------------------------------------


def test_overall_is_most_severe_hazard():
    result = assess(wind_mph=30.0, rain_in_per_hr=0.3, snow_in_per_hr=0.0, load_weight_lb=10_000)
    assert (result.wind, result.rain, result.snow) == (M, H, L)
    assert result.overall is H
    assert result.driving_hazard is Hazard.RAIN
    assert result.data_complete


def test_tied_hazards_report_wind_first_deterministically():
    result = assess(wind_mph=36.0, rain_in_per_hr=0.3, snow_in_per_hr=1.5, load_weight_lb=0)
    assert result.overall is H
    assert result.driving_hazard is Hazard.WIND


def test_all_calm_is_low():
    result = assess(wind_mph=5.0, rain_in_per_hr=0.0, snow_in_per_hr=0.0, load_weight_lb=0)
    assert result.overall is L
    assert result.driving_hazard is None  # nothing elevates the risk


def test_all_missing_is_unknown():
    result = assess(wind_mph=None, rain_in_per_hr=None, snow_in_per_hr=None, load_weight_lb=0)
    assert result.overall is U
    assert result.driving_hazard is None
    assert not result.data_complete


def test_partial_data_never_yields_low():
    result = assess(wind_mph=5.0, rain_in_per_hr=None, snow_in_per_hr=0.0, load_weight_lb=0)
    assert result.overall is U
    assert not result.data_complete


def test_partial_data_still_reports_known_elevated_risk():
    result = assess(wind_mph=50.0, rain_in_per_hr=None, snow_in_per_hr=0.0, load_weight_lb=0)
    assert result.overall is S
    assert result.driving_hazard is Hazard.WIND
    assert not result.data_complete


def test_max_level_ignores_unknown():
    assert max_level([L, U, H]) is H
    assert max_level([U, U]) is None
    assert max_level([]) is None
