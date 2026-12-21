import pytest

from routing.services.risk import (
    RiskLevel,
    classify_wind,
    classify_rain,
    classify_snow,
    calculate_weather_risk,
)


@pytest.mark.parametrize(
    "wind,load,expected",
    [
        (0, 20000, RiskLevel.LOW),
        (24.99, 20000, RiskLevel.LOW),
        (25, 20000, RiskLevel.MODERATE),
        (34.99, 20000, RiskLevel.MODERATE),
        (35, 20000, RiskLevel.HIGH),
        (44.99, 20000, RiskLevel.HIGH),
        (45, 20000, RiskLevel.SEVERE),
        (54.99, 20000, RiskLevel.SEVERE),
        (55, 0, RiskLevel.NO_TRAVEL),
        (55, 80000, RiskLevel.NO_TRAVEL),
        (70, 20000, RiskLevel.NO_TRAVEL),
        (45, 30000, RiskLevel.SEVERE),
        (45, 30001, RiskLevel.NO_TRAVEL),
        (54, 30001, RiskLevel.NO_TRAVEL),
        (35, 40000, RiskLevel.HIGH),
        (35, 40001, RiskLevel.SEVERE),
        (44, 40001, RiskLevel.SEVERE),
        (34, 50000, RiskLevel.MODERATE),
        (44.99, 30001, RiskLevel.HIGH),
    ],
)
def test_wind_thresholds(wind, load, expected):
    assert classify_wind(wind, load) == expected


@pytest.mark.parametrize(
    "rain,expected",
    [
        (0, RiskLevel.LOW),
        (0.099, RiskLevel.LOW),
        (0.10, RiskLevel.MODERATE),
        (0.249, RiskLevel.MODERATE),
        (0.25, RiskLevel.HIGH),
        (0.499, RiskLevel.HIGH),
        (0.50, RiskLevel.SEVERE),
        (1.00, RiskLevel.SEVERE),
        (1.001, RiskLevel.NO_TRAVEL),
    ],
)
def test_rain_thresholds(rain, expected):
    assert classify_rain(rain) == expected


@pytest.mark.parametrize(
    "snow,expected",
    [
        (0, RiskLevel.LOW),
        (0.499, RiskLevel.LOW),
        (0.5, RiskLevel.MODERATE),
        (0.999, RiskLevel.MODERATE),
        (1.0, RiskLevel.HIGH),
        (1.999, RiskLevel.HIGH),
        (2.0, RiskLevel.SEVERE),
        (3.0, RiskLevel.SEVERE),
        (3.001, RiskLevel.NO_TRAVEL),
    ],
)
def test_snow_thresholds(snow, expected):
    assert classify_snow(snow) == expected


@pytest.mark.parametrize(
    "wind,rain,snow,load,expected",
    [
        (10, 0, 0, 20000, RiskLevel.LOW),
        (25, 0, 0, 20000, RiskLevel.MODERATE),
        (10, 0.3, 0, 20000, RiskLevel.HIGH),
        (10, 0, 2.5, 20000, RiskLevel.SEVERE),
        (45, 0, 0, 35000, RiskLevel.NO_TRAVEL),
        (10, 1.5, 0, 20000, RiskLevel.NO_TRAVEL),
        (10, 0, 4, 20000, RiskLevel.NO_TRAVEL),
        (35, 0.2, 1.5, 45000, RiskLevel.SEVERE),
    ],
)
def test_combined_risk(wind, rain, snow, load, expected):
    result = calculate_weather_risk(
        wind, rain, snow, load
    )
    assert result.overall == expected


def test_individual_risk_levels_preserved():
    result = calculate_weather_risk(
        35, 0.15, 2.5, 20000
    )

    assert result.wind == RiskLevel.HIGH
    assert result.rain == RiskLevel.MODERATE
    assert result.snow == RiskLevel.SEVERE
    assert result.overall == RiskLevel.SEVERE


@pytest.mark.parametrize(
    "invalid",
    [-1, float("nan"), float("inf"),
     float("-inf"), None, True, "invalid"],
)
def test_invalid_measurements(invalid):
    with pytest.raises(ValueError):
        classify_wind(invalid, 20000)

    with pytest.raises(ValueError):
        classify_wind(25, invalid)

    with pytest.raises(ValueError):
        classify_rain(invalid)

    with pytest.raises(ValueError):
        classify_snow(invalid)
