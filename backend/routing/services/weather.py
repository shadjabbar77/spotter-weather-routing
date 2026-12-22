"""Batched hourly weather forecasts from Open-Meteo."""

import os

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import isfinite

import httpx

from .valhalla import Coordinate
from .weather_quota import weather_quota
from django.conf import settings


class WeatherProviderError(Exception):
    """Weather provider request or response failure."""


class WeatherUnavailableError(Exception):
    """Weather is unavailable for the requested time."""


@dataclass(frozen=True)
class WeatherSample:
    forecast_time: datetime
    wind_mph: float
    rain_inches_per_hour: float
    snow_inches_per_hour: float


@dataclass(frozen=True)
class LocationForecast:
    coordinate: Coordinate
    samples: tuple[WeatherSample, ...]

    def at(self, arrival_time: datetime) -> WeatherSample:

        if (
            not isinstance(arrival_time, datetime)
            or arrival_time.utcoffset() is None
        ):
            raise ValueError(
                "Arrival time must include a timezone."
            )

        arrival = arrival_time.astimezone(timezone.utc)

        hour = arrival.replace(
            minute=0,
            second=0,
            microsecond=0,
        )

        # Precipitation represents the preceding hour.
        # Use the interval ending at the next hour.
        precipitation_hour = hour + timedelta(hours=1)

        by_time = {
            sample.forecast_time: sample
            for sample in self.samples
        }

        wind = by_time.get(hour)
        precipitation = by_time.get(precipitation_hour)

        if wind is None or precipitation is None:
            raise WeatherUnavailableError(
                "Forecast unavailable for requested arrival time."
            )

        return WeatherSample(
            forecast_time=arrival,
            wind_mph=wind.wind_mph,
            rain_inches_per_hour=(
                precipitation.rain_inches_per_hour
            ),
            snow_inches_per_hour=(
                precipitation.snow_inches_per_hour
            ),
        )


def validate_measurement(value):

    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(value)
        or value < 0
    ):
        raise ValueError("Invalid weather measurement.")

    return float(value)


def parse_forecast(
    coordinate: Coordinate,
    payload: dict,
) -> LocationForecast:

    units = payload["hourly_units"]

    expected_units = {
        "wind_speed_10m": "mp/h",
        "rain": "mm",
        "snowfall": "cm",
    }

    for name, unit in expected_units.items():

        if units.get(name) != unit:
            raise ValueError(
                f"Unexpected weather unit for {name}."
            )

    if payload.get("utc_offset_seconds", 0) != 0:
        raise ValueError("Expected UTC forecast timestamps.")

    hourly = payload["hourly"]

    timestamps = hourly["time"]
    winds = hourly["wind_speed_10m"]
    rains = hourly["rain"]
    snows = hourly["snowfall"]

    if not (
        len(timestamps)
        == len(winds)
        == len(rains)
        == len(snows)
    ):
        raise ValueError(
            "Weather forecast arrays have different lengths."
        )

    samples = []
    seen = set()

    for timestamp, wind, rain, snow in zip(
        timestamps,
        winds,
        rains,
        snows,
    ):

        parsed = datetime.fromisoformat(timestamp)

        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        else:
            parsed = parsed.astimezone(timezone.utc)

        if (
            parsed.minute
            or parsed.second
            or parsed.microsecond
        ):
            raise ValueError("Expected hourly timestamps.")

        if parsed in seen:
            raise ValueError("Duplicate forecast timestamp.")

        seen.add(parsed)

        # Never substitute zero for missing weather.
        if any(v is None for v in (wind, rain, snow)):
            continue

        samples.append(
            WeatherSample(
                forecast_time=parsed,
                wind_mph=validate_measurement(wind),
                rain_inches_per_hour=(
                    validate_measurement(rain) / 25.4
                ),
                snow_inches_per_hour=(
                    validate_measurement(snow) / 2.54
                ),
            )
        )

    if not samples:
        raise ValueError("No usable weather forecasts.")

    samples.sort(key=lambda sample: sample.forecast_time)

    return LocationForecast(
        coordinate=coordinate,
        samples=tuple(samples),
    )


class OpenMeteoClient:

    def __init__(
        self,
        base_url=None,
        timeout=30,
        batch_size=20,
        transport=None,
    ):

        if (
            type(batch_size) is not int
            or not 1 <= batch_size <= 50
        ):
            raise ValueError("Invalid weather batch size.")

        self.base_url = (
            base_url
            or os.getenv(
                "OPEN_METEO_BASE_URL",
                "https://api.open-meteo.com",
            )
        ).rstrip("/")

        self.timeout = timeout
        self.batch_size = batch_size
        self.transport = transport

    def get_forecasts(
        self,
        coordinates,
        forecast_days=4,
    ) -> dict[Coordinate, LocationForecast]:

        if (
            type(forecast_days) is not int
            or not 1 <= forecast_days <= 7
        ):
            raise ValueError(
                "Forecast days must be between 1 and 7."
            )

        coordinates = list(coordinates)

        if any(
            not isinstance(point, Coordinate)
            for point in coordinates
        ):
            raise ValueError("Invalid weather coordinates.")

        unique = list(dict.fromkeys(coordinates))

        if not unique:
            return {}

        if getattr(settings, "WEATHER_QUOTA_ENABLED", False):
            weather_quota.reserve(len(unique))

        forecasts = {}

        try:

            with httpx.Client(
                timeout=self.timeout,
                transport=self.transport,
            ) as client:

                for start in range(
                    0, len(unique), self.batch_size
                ):

                    batch = unique[
                        start:start + self.batch_size
                    ]

                    params = {
                        "latitude": ",".join(
                            str(point.lat) for point in batch
                        ),
                        "longitude": ",".join(
                            str(point.lon) for point in batch
                        ),
                        "hourly": (
                            "wind_speed_10m,rain,snowfall"
                        ),
                        "wind_speed_unit": "mph",
                        "precipitation_unit": "mm",
                        "timezone": "UTC",
                        "forecast_days": forecast_days,
                    }

                    response = client.get(
                        f"{self.base_url}/v1/forecast",
                        params=params,
                    )

                    response.raise_for_status()

                    payload = response.json()

                    if isinstance(payload, dict):
                        payload = [payload]

                    if (
                        not isinstance(payload, list)
                        or len(payload) != len(batch)
                    ):
                        raise ValueError(
                            "Unexpected forecast location count."
                        )

                    for coordinate, item in zip(
                        batch, payload
                    ):

                        forecasts[coordinate] = (
                            parse_forecast(coordinate, item)
                        )

            return forecasts

        except (
            httpx.HTTPError,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
        ) as exc:

            raise WeatherProviderError(
                "Unable to retrieve valid weather forecasts."
            ) from exc
