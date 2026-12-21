"""Deterministic weather risk classification."""

from dataclasses import dataclass
from enum import IntEnum
from math import isfinite


class RiskLevel(IntEnum):
    LOW = 0
    MODERATE = 1
    HIGH = 2
    SEVERE = 3
    NO_TRAVEL = 4


@dataclass(frozen=True)
class WeatherRisk:
    wind: RiskLevel
    rain: RiskLevel
    snow: RiskLevel
    overall: RiskLevel


def validate_measurement(value: float, name: str) -> None:
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(value)
        or value < 0
    ):
        raise ValueError(
            f"{name} must be a finite, non-negative number."
        )


def classify_wind(
    wind_mph: float,
    load_lb: float
) -> RiskLevel:
    validate_measurement(wind_mph, "Wind speed")
    validate_measurement(load_lb, "Load weight")

    if wind_mph >= 55:
        return RiskLevel.NO_TRAVEL

    if wind_mph >= 45:
        if load_lb > 30000:
            return RiskLevel.NO_TRAVEL
        return RiskLevel.SEVERE

    if wind_mph >= 35:
        if load_lb > 40000:
            return RiskLevel.SEVERE
        return RiskLevel.HIGH

    if wind_mph >= 25:
        return RiskLevel.MODERATE

    return RiskLevel.LOW


def classify_rain(rain_in_hr: float) -> RiskLevel:
    validate_measurement(rain_in_hr, "Rain rate")

    if rain_in_hr > 1.0:
        return RiskLevel.NO_TRAVEL

    if rain_in_hr >= 0.50:
        return RiskLevel.SEVERE

    if rain_in_hr >= 0.25:
        return RiskLevel.HIGH

    if rain_in_hr >= 0.10:
        return RiskLevel.MODERATE

    return RiskLevel.LOW


def classify_snow(snow_in_hr: float) -> RiskLevel:
    validate_measurement(snow_in_hr, "Snow rate")

    if snow_in_hr > 3.0:
        return RiskLevel.NO_TRAVEL

    if snow_in_hr >= 2.0:
        return RiskLevel.SEVERE

    if snow_in_hr >= 1.0:
        return RiskLevel.HIGH

    if snow_in_hr >= 0.5:
        return RiskLevel.MODERATE

    return RiskLevel.LOW


def calculate_weather_risk(
    wind_mph: float,
    rain_in_hr: float,
    snow_in_hr: float,
    load_lb: float
) -> WeatherRisk:
    wind = classify_wind(wind_mph, load_lb)
    rain = classify_rain(rain_in_hr)
    snow = classify_snow(snow_in_hr)

    return WeatherRisk(
        wind=wind,
        rain=rain,
        snow=snow,
        overall=max(wind, rain, snow),
    )
