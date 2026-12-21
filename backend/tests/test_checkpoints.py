from datetime import datetime, timedelta, timezone

import pytest

from routing.services.valhalla import (
    Coordinate,
    RouteLeg,
    TruckRoute,
)

from routing.services.checkpoints import (
    generate_checkpoints,
    haversine_miles,
    interpolate_coordinate,
)


DEPARTURE = datetime(
    2026, 12, 22, 12, 0,
    tzinfo=timezone.utc,
)


def make_route(distance=185, duration=10800):

    geometry = (
        Coordinate(41, -87),
        Coordinate(40, -87),
        Coordinate(39, -87),
    )

    return TruckRoute(
        route_id="route-1",
        distance_miles=distance,
        duration_seconds=duration,
        geometry=geometry,
        legs=(
            RouteLeg(
                distance_miles=distance,
                duration_seconds=duration,
                geometry=geometry,
            ),
        ),
    )


@pytest.mark.parametrize(
    "interval,expected_count",
    [
        (10, 20),
        (25, 9),
        (50, 5),
    ],
)
def test_checkpoint_intervals(
    interval,
    expected_count,
):
    route = make_route()

    checkpoints = generate_checkpoints(
        route,
        DEPARTURE,
        interval,
    )

    assert len(checkpoints) == expected_count

    assert checkpoints[0].distance_miles == 0
    assert checkpoints[-1].distance_miles == 185

    for a, b in zip(
        checkpoints[:-2],
        checkpoints[1:-1],
    ):
        assert (
            b.distance_miles - a.distance_miles
        ) == interval


def test_origin_checkpoint():
    route = make_route()

    first = generate_checkpoints(
        route, DEPARTURE
    )[0]

    assert first.coordinate == route.geometry[0]
    assert first.elapsed_seconds == 0
    assert first.arrival_time == DEPARTURE


def test_destination_checkpoint():
    route = make_route()

    last = generate_checkpoints(
        route, DEPARTURE
    )[-1]

    assert last.coordinate == route.geometry[-1]
    assert last.distance_miles == 185
    assert last.elapsed_seconds == 10800

    assert last.arrival_time == (
        DEPARTURE + timedelta(hours=3)
    )


def test_exact_interval_multiple():
    route = make_route(distance=100)

    checkpoints = generate_checkpoints(
        route, DEPARTURE, 25
    )

    assert [
        c.distance_miles for c in checkpoints
    ] == [0, 25, 50, 75, 100]


def test_short_route():
    route = make_route(distance=5)

    checkpoints = generate_checkpoints(
        route, DEPARTURE, 25
    )

    assert len(checkpoints) == 2


def test_final_partial_segment():
    route = make_route(distance=185)

    checkpoints = generate_checkpoints(
        route, DEPARTURE, 25
    )

    assert (
        checkpoints[-1].distance_miles
        - checkpoints[-2].distance_miles
    ) == 10


def test_checkpoint_eta():
    route = make_route(
        distance=100,
        duration=7200,
    )

    checkpoints = generate_checkpoints(
        route, DEPARTURE, 25
    )

    assert checkpoints[1].elapsed_seconds == (
        pytest.approx(1800)
    )

    assert checkpoints[2].arrival_time == (
        DEPARTURE + timedelta(hours=1)
    )


def test_monotonic_arrival_times():
    checkpoints = generate_checkpoints(
        make_route(),
        DEPARTURE,
        10,
    )

    assert all(
        a.arrival_time < b.arrival_time
        for a, b in zip(
            checkpoints,
            checkpoints[1:],
        )
    )


def test_checkpoint_indexes():
    checkpoints = generate_checkpoints(
        make_route(), DEPARTURE
    )

    assert [c.index for c in checkpoints] == list(
        range(len(checkpoints))
    )


@pytest.mark.parametrize(
    "interval",
    [0, -10, 15, 100, None, True, 25.0],
)
def test_invalid_intervals(interval):
    with pytest.raises(ValueError):
        generate_checkpoints(
            make_route(),
            DEPARTURE,
            interval,
        )


def test_naive_departure_time():
    with pytest.raises(ValueError):
        generate_checkpoints(
            make_route(),
            datetime(2026, 12, 22, 12),
        )


def test_timezone_normalization():
    local = datetime(
        2026, 12, 22, 5,
        tzinfo=timezone(timedelta(hours=-7)),
    )

    checkpoints = generate_checkpoints(
        make_route(), local
    )

    assert checkpoints[0].arrival_time == DEPARTURE
    assert checkpoints[0].arrival_time.tzinfo == (
        timezone.utc
    )


def test_haversine_same_point():
    point = Coordinate(40, -87)

    assert haversine_miles(point, point) == 0


def test_haversine_one_degree():
    distance = haversine_miles(
        Coordinate(0, 0),
        Coordinate(1, 0),
    )

    assert distance == pytest.approx(
        69.09, abs=0.1
    )


def test_coordinate_interpolation():
    point = interpolate_coordinate(
        Coordinate(40, -87),
        Coordinate(42, -85),
        0.5,
    )

    assert point.lat == pytest.approx(41)
    assert point.lon == pytest.approx(-86)


def test_antimeridian_interpolation():
    point = interpolate_coordinate(
        Coordinate(0, 179),
        Coordinate(0, -179),
        0.5,
    )

    assert abs(point.lon) == pytest.approx(180)


def test_multiple_leg_timing():
    a = Coordinate(40, -87)
    b = Coordinate(41, -87)
    c = Coordinate(42, -87)

    route = TruckRoute(
        route_id="route-1",
        distance_miles=100,
        duration_seconds=10800,
        geometry=(a, b, c),
        legs=(
            RouteLeg(50, 3600, (a, b)),
            RouteLeg(50, 7200, (b, c)),
        ),
    )

    checkpoints = generate_checkpoints(
        route, DEPARTURE, 25
    )

    assert checkpoints[2].coordinate == b
    assert checkpoints[2].elapsed_seconds == (
        pytest.approx(3600)
    )
    assert checkpoints[3].elapsed_seconds == (
        pytest.approx(7200)
    )


def test_duplicate_geometry_points():
    a = Coordinate(40, -87)
    b = Coordinate(41, -87)

    route = TruckRoute(
        route_id="route-1",
        distance_miles=50,
        duration_seconds=3600,
        geometry=(a, a, b),
        legs=(
            RouteLeg(50, 3600, (a, a, b)),
        ),
    )

    checkpoints = generate_checkpoints(
        route, DEPARTURE, 25
    )

    assert len(checkpoints) == 3


def test_zero_length_geometry():
    a = Coordinate(40, -87)

    route = TruckRoute(
        route_id="route-1",
        distance_miles=50,
        duration_seconds=3600,
        geometry=(a, a),
        legs=(
            RouteLeg(50, 3600, (a, a)),
        ),
    )

    with pytest.raises(ValueError):
        generate_checkpoints(route, DEPARTURE)
