from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest

from routing.services.planner import (
    TripPlanner,
    TripPlanningError,
)

from routing.services.valhalla import (
    Coordinate,
    RouteLeg,
    TruckRoute,
)

from routing.services.geocoding import GeocodedLocation

from routing.services.weather import (
    WeatherSample,
    WeatherUnavailableError,
)


START = Coordinate(41, -87)
END = Coordinate(39, -86)


def make_route(route_id, midpoint, duration):

    geometry = (START, midpoint, END)

    return TruckRoute(
        route_id=route_id,
        distance_miles=100,
        duration_seconds=duration,
        geometry=geometry,
        legs=(
            RouteLeg(
                100,
                duration,
                geometry,
            ),
        ),
    )


class FakeForecast:

    def __init__(self, coordinate, wind_function):

        self.coordinate = coordinate
        self.wind_function = wind_function

    def at(self, timestamp):

        return WeatherSample(
            forecast_time=timestamp,
            wind_mph=self.wind_function(
                self.coordinate,
                timestamp,
            ),
            rain_inches_per_hour=0,
            snow_inches_per_hour=0,
        )


def make_planner(wind_function=None, route_count=3):

    if wind_function is None:
        wind_function = lambda point, timestamp: 10

    geocoder = Mock()

    geocoder.geocode.side_effect = [
        GeocodedLocation("Origin", "Origin", START),
        GeocodedLocation("Destination", "Destination", END),
    ]

    router = Mock()

    router.get_routes.return_value = [
        make_route(
            "route-1",
            Coordinate(40, -88),
            7200,
        ),
        make_route(
            "route-2",
            Coordinate(40, -86),
            9000,
        ),
        make_route(
            "route-3",
            Coordinate(40, -85),
            10800,
        ),
    ][:route_count]

    weather = Mock()

    weather.get_forecasts.side_effect = (
        lambda coordinates, forecast_days: {
            point: FakeForecast(
                point,
                wind_function,
            )
            for point in set(coordinates)
        }
    )

    return TripPlanner(
        geocoder=geocoder,
        router=router,
        weather=weather,
    )


def plan(planner, load=20000, interval=25):

    return planner.plan(
        origin="Origin",
        destination="Destination",
        departure_time=(
            datetime.now(timezone.utc)
            + timedelta(hours=1)
        ),
        load_lb=load,
        interval_miles=interval,
    )


def test_complete_trip():

    result = plan(make_planner())

    assert result["route_count"] == 3
    assert result["recommended_route_id"] == "route-1"
    assert result["warnings"] == []


def test_fastest_route_when_risks_equal():

    result = plan(make_planner())

    assert [
        route["route_id"]
        for route in result["routes"]
    ] == ["route-1", "route-2", "route-3"]


def test_safer_route_beats_faster_route():

    planner = make_planner(
        lambda point, timestamp:
            46 if point.lon < -87 else 10
    )

    result = plan(planner)

    assert result["recommended_route_id"] == "route-2"


def test_heavy_load_restriction():

    planner = make_planner(
        lambda point, timestamp: 46
    )

    result = plan(planner, load=35000)

    assert result["recommended_route_id"] is None

    assert all(
        not route["summary"]["is_travel_allowed"]
        for route in result["routes"]
    )


def test_extreme_wind_blocks_all_routes():

    planner = make_planner(
        lambda point, timestamp: 55
    )

    result = plan(planner, load=10000)

    assert result["recommended_route_id"] is None
    assert len(result["routes"]) == 3
    assert result["warnings"]


def test_severe_risk_load_rule():

    planner = make_planner(
        lambda point, timestamp: 38
    )

    result = plan(planner, load=45000)

    for route in result["routes"]:

        assert route["summary"]["severe_miles"] == (
            pytest.approx(100)
        )

        assert route["summary"]["average_risk"] == 3


def test_high_risk_without_heavy_load():

    planner = make_planner(
        lambda point, timestamp: 38
    )

    result = plan(planner, load=20000)

    for route in result["routes"]:

        assert route["summary"]["high_miles"] == (
            pytest.approx(100)
        )


@pytest.mark.parametrize(
    "interval,count",
    [(10, 11), (25, 5), (50, 3)],
)
def test_sampling_intervals(interval, count):

    result = plan(
        make_planner(),
        interval=interval,
    )

    for route in result["routes"]:

        assert len(route["checkpoints"]) == count
        assert len(route["segments"]) == count - 1


def test_segment_distances_match_route():

    result = plan(make_planner())

    for route in result["routes"]:

        total = sum(
            segment["distance_miles"]
            for segment in route["segments"]
        )

        assert total == pytest.approx(
            route["distance_miles"]
        )


def test_conservative_segment_risk():

    planner = make_planner(
        lambda point, timestamp:
            55 if point == START else 10
    )

    result = plan(planner)

    for route in result["routes"]:

        assert route["segments"][0]["risk"] == "NO_TRAVEL"

        assert route["summary"]["no_travel_miles"] == (
            pytest.approx(25)
        )


def test_heatmap_frames():

    result = plan(make_planner())

    heatmap = result["heatmap"]

    assert heatmap["min_hour"] == 0
    assert heatmap["max_hour"] == 48

    for location in heatmap["locations"]:

        assert len(location["frames"]) == 49

        assert [
            frame["hour"]
            for frame in location["frames"]
        ] == list(range(49))


def test_heatmap_weather_changes_with_time():

    planner = make_planner(
        lambda point, timestamp:
            10 if timestamp.hour < 12 else 40
    )

    result = plan(planner)

    frames = result["heatmap"]["locations"][0]["frames"]

    assert len({
        frame["risk"] for frame in frames
    }) > 1


def test_fewer_routes_warning():

    result = plan(
        make_planner(route_count=2)
    )

    assert result["route_count"] == 2
    assert result["warnings"]


def test_no_routes():

    with pytest.raises(TripPlanningError):

        plan(make_planner(route_count=0))


def test_missing_weather_blocks_recommendation():

    def unavailable(point, timestamp):

        raise WeatherUnavailableError(
            "Missing forecast"
        )

    with pytest.raises(WeatherUnavailableError):

        plan(make_planner(unavailable))


def test_invalid_load():

    with pytest.raises(ValueError):

        plan(make_planner(), load=-100)


def test_invalid_interval():

    with pytest.raises(ValueError):

        plan(make_planner(), interval=15)


def test_past_departure():

    planner = make_planner()

    with pytest.raises(TripPlanningError):

        planner.plan(
            "Origin",
            "Destination",
            datetime.now(timezone.utc)
            - timedelta(hours=1),
            20000,
        )


def test_departure_outside_supported_window():

    planner = make_planner()

    with pytest.raises(TripPlanningError):

        planner.plan(
            "Origin",
            "Destination",
            datetime.now(timezone.utc)
            + timedelta(hours=49),
            20000,
        )


def test_naive_departure():

    with pytest.raises(ValueError):

        make_planner().plan(
            "Origin",
            "Destination",
            datetime.now(),
            20000,
        )


def test_geojson_coordinate_order():

    result = plan(make_planner())

    for route in result["routes"]:

        assert route["geometry"][0] == [
            START.lon,
            START.lat,
        ]


def test_weather_coordinates_deduplicated():

    planner = make_planner()

    result = plan(planner)

    checkpoint_count = sum(
        len(route["checkpoints"])
        for route in result["routes"]
    )

    assert len(
        result["heatmap"]["locations"]
    ) < checkpoint_count
