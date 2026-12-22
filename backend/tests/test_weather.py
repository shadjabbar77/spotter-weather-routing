from datetime import datetime, timezone

import httpx
import pytest

from routing.services.valhalla import Coordinate

from routing.services.weather import (
    OpenMeteoClient,
    WeatherProviderError,
    WeatherUnavailableError,
    parse_forecast,
)


POINT = Coordinate(41.8781, -87.6298)
SECOND = Coordinate(39.7684, -86.1581)

ARRIVAL = datetime(
    2026, 12, 22, 1, 30,
    tzinfo=timezone.utc,
)


def make_payload():

    return {
        "utc_offset_seconds": 0,
        "hourly_units": {
            "wind_speed_10m": "mp/h",
            "rain": "mm",
            "snowfall": "cm",
        },
        "hourly": {
            "time": [
                "2026-12-22T00:00",
                "2026-12-22T01:00",
                "2026-12-22T02:00",
            ],
            "wind_speed_10m": [10, 35, 45],
            "rain": [0, 2.54, 12.7],
            "snowfall": [0, 1.27, 2.54],
        },
    }


def make_client(payload, status=200, batch_size=20):

    def handler(request):

        assert request.method == "GET"
        assert request.url.path == "/v1/forecast"
        assert request.url.params["timezone"] == "UTC"
        assert request.url.params["wind_speed_unit"] == "mph"
        assert request.url.params["precipitation_unit"] == "mm"

        return httpx.Response(status, json=payload)

    return OpenMeteoClient(
        base_url="https://weather.example.com",
        transport=httpx.MockTransport(handler),
        batch_size=batch_size,
    )


def test_parse_weather_forecast():

    forecast = parse_forecast(POINT, make_payload())

    assert forecast.coordinate == POINT
    assert len(forecast.samples) == 3


def test_wind_units():

    forecast = parse_forecast(POINT, make_payload())

    assert forecast.samples[1].wind_mph == 35


def test_rain_conversion():

    forecast = parse_forecast(POINT, make_payload())

    assert forecast.samples[1].rain_inches_per_hour == (
        pytest.approx(0.1)
    )


def test_snow_conversion():

    forecast = parse_forecast(POINT, make_payload())

    assert forecast.samples[1].snow_inches_per_hour == (
        pytest.approx(0.5)
    )


def test_eta_weather_selection():

    forecast = parse_forecast(POINT, make_payload())

    sample = forecast.at(ARRIVAL)

    assert sample.wind_mph == 35

    assert sample.rain_inches_per_hour == (
        pytest.approx(0.5)
    )

    assert sample.snow_inches_per_hour == (
        pytest.approx(1.0)
    )


def test_naive_arrival_rejected():

    forecast = parse_forecast(POINT, make_payload())

    with pytest.raises(ValueError):

        forecast.at(datetime(2026, 12, 22, 1))


def test_outside_forecast_range():

    forecast = parse_forecast(POINT, make_payload())

    with pytest.raises(WeatherUnavailableError):

        forecast.at(
            datetime(
                2026, 12, 25, 12,
                tzinfo=timezone.utc,
            )
        )


def test_missing_weather_not_zero():

    payload = make_payload()

    payload["hourly"]["rain"][2] = None

    forecast = parse_forecast(POINT, payload)

    with pytest.raises(WeatherUnavailableError):

        forecast.at(ARRIVAL)


def test_invalid_weather_units():

    payload = make_payload()

    payload["hourly_units"]["rain"] = "inch"

    with pytest.raises(ValueError):

        parse_forecast(POINT, payload)


def test_mismatched_array_lengths():

    payload = make_payload()

    payload["hourly"]["rain"] = [0]

    with pytest.raises(ValueError):

        parse_forecast(POINT, payload)


def test_duplicate_timestamps():

    payload = make_payload()

    payload["hourly"]["time"][1] = (
        payload["hourly"]["time"][0]
    )

    with pytest.raises(ValueError):

        parse_forecast(POINT, payload)


@pytest.mark.parametrize(
    "value",
    [-1, True, "invalid", float("nan"), float("inf")],
)
def test_invalid_measurement(value):

    payload = make_payload()

    payload["hourly"]["wind_speed_10m"][0] = value

    with pytest.raises(ValueError):

        parse_forecast(POINT, payload)


def test_single_location():

    client = make_client(make_payload())

    forecasts = client.get_forecasts([POINT])

    assert list(forecasts) == [POINT]


def test_multiple_locations():

    client = make_client([
        make_payload(),
        make_payload(),
    ])

    forecasts = client.get_forecasts([POINT, SECOND])

    assert len(forecasts) == 2


def test_duplicate_coordinates_removed():

    client = make_client(make_payload())

    forecasts = client.get_forecasts([
        POINT, POINT, POINT,
    ])

    assert len(forecasts) == 1


def test_batch_splitting():

    calls = []

    def handler(request):

        calls.append(request)

        return httpx.Response(
            200,
            json=make_payload(),
        )

    client = OpenMeteoClient(
        base_url="https://weather.example.com",
        batch_size=1,
        transport=httpx.MockTransport(handler),
    )

    forecasts = client.get_forecasts([
        POINT, SECOND,
    ])

    assert len(forecasts) == 2
    assert len(calls) == 2


def test_empty_coordinates():

    client = make_client({})

    assert client.get_forecasts([]) == {}


def test_wrong_location_count():

    client = make_client(make_payload())

    with pytest.raises(WeatherProviderError):

        client.get_forecasts([POINT, SECOND])


@pytest.mark.parametrize(
    "status",
    [400, 429, 500, 503],
)
def test_provider_http_error(status):

    client = make_client(
        {"error": "Weather provider failure"},
        status=status,
    )

    with pytest.raises(WeatherProviderError):

        client.get_forecasts([POINT])


def test_provider_timeout():

    def handler(request):

        raise httpx.ReadTimeout(
            "Weather timeout",
            request=request,
        )

    client = OpenMeteoClient(
        base_url="https://weather.example.com",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(WeatherProviderError):

        client.get_forecasts([POINT])


@pytest.mark.parametrize(
    "days",
    [0, -1, 8, True, None],
)
def test_invalid_forecast_days(days):

    client = make_client({})

    with pytest.raises(ValueError):

        client.get_forecasts(
            [POINT],
            forecast_days=days,
        )


def test_non_utc_response():

    payload = make_payload()

    payload["utc_offset_seconds"] = 3600

    with pytest.raises(ValueError):

        parse_forecast(POINT, payload)


def test_weather_client_reserves_unique_locations(
    settings, monkeypatch
):
    from routing.services.weather_quota import WeatherQuota
    from routing.services import weather

    settings.WEATHER_QUOTA_ENABLED = True

    quota = WeatherQuota(limits=((60, 1),))

    monkeypatch.setattr(weather, "weather_quota", quota)

    client = make_client(make_payload())

    result = client.get_forecasts([POINT, POINT])

    assert len(result) == 1
    assert len(quota.events) == 1
    assert quota.events[0][1] == 1


def test_weather_quota_blocks_external_requests(
    settings, monkeypatch
):
    from routing.services.weather_quota import (
        WeatherQuota,
        WeatherQuotaExceeded,
    )
    from routing.services import weather

    settings.WEATHER_QUOTA_ENABLED = True

    quota = WeatherQuota(limits=((60, 1),))

    monkeypatch.setattr(weather, "weather_quota", quota)

    def handler(request):
        pytest.fail("External request must not be made.")

    client = OpenMeteoClient(
        transport=httpx.MockTransport(handler)
    )

    with pytest.raises(WeatherQuotaExceeded):
        client.get_forecasts([POINT, SECOND])
