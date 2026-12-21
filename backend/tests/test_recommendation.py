import pytest

from routing.services.risk import RiskLevel
from routing.services.recommendation import (
    RiskSegment,
    summarize_route,
    rank_routes,
    recommend_route,
)


def make_route(
    route_id,
    duration=3600,
    low=0,
    moderate=0,
    high=0,
    severe=0,
    no_travel=0,
):
    distances = {
        RiskLevel.LOW: low,
        RiskLevel.MODERATE: moderate,
        RiskLevel.HIGH: high,
        RiskLevel.SEVERE: severe,
        RiskLevel.NO_TRAVEL: no_travel,
    }

    segments = [
        RiskSegment(distance, risk)
        for risk, distance in distances.items()
        if distance > 0
    ]

    return summarize_route(
        route_id,
        duration,
        segments,
    )


def test_route_distance_summary():
    route = make_route(
        "A",
        low=40,
        moderate=20,
        high=15,
        severe=10,
        no_travel=5,
    )

    assert route.distance_miles == 90
    assert route.low_miles == 40
    assert route.moderate_miles == 20
    assert route.high_miles == 15
    assert route.severe_miles == 10
    assert route.no_travel_miles == 5


def test_distance_weighted_average_risk():
    route = make_route(
        "A",
        low=75,
        severe=25,
    )

    assert route.average_risk == pytest.approx(0.75)


def test_unequal_segment_distances():
    route = summarize_route(
        "A",
        3600,
        [
            RiskSegment(25, RiskLevel.LOW),
            RiskSegment(25, RiskLevel.LOW),
            RiskSegment(5, RiskLevel.SEVERE),
        ],
    )

    assert route.distance_miles == 55
    assert route.severe_miles == 5
    assert route.average_risk == pytest.approx(15 / 55)


def test_severe_miles_first_priority():
    a = make_route("A", severe=10, low=90)
    b = make_route(
        "B",
        duration=7200,
        high=100,
    )

    assert recommend_route([a, b]) == b


def test_high_miles_second_priority():
    a = make_route("A", high=20, low=80)
    b = make_route(
        "B",
        duration=7200,
        high=10,
        moderate=90,
    )

    assert recommend_route([a, b]) == b


def test_average_risk_third_priority():
    a = make_route("A", moderate=100)
    b = make_route(
        "B",
        duration=7200,
        low=50,
        moderate=50,
    )

    assert recommend_route([a, b]) == b


def test_travel_time_fourth_priority():
    a = make_route("A", duration=7200, low=100)
    b = make_route("B", duration=3600, low=100)

    assert recommend_route([a, b]) == b


def test_no_travel_route_excluded():
    a = make_route("A", low=99, no_travel=1)
    b = make_route("B", severe=100)

    assert not a.is_travel_allowed
    assert b.is_travel_allowed
    assert recommend_route([a, b]) == b


def test_all_routes_no_travel():
    routes = [
        make_route("A", no_travel=10),
        make_route("B", no_travel=20),
        make_route("C", no_travel=30),
    ]

    assert recommend_route(routes) is None


def test_empty_routes():
    assert recommend_route([]) is None
    assert rank_routes([]) == []


def test_three_route_ranking():
    a = make_route(
        "A", severe=20, low=80
    )
    b = make_route(
        "B", high=30, low=70
    )
    c = make_route(
        "C", duration=7200, high=10, low=90
    )

    assert rank_routes([a, b, c]) == [c, b, a]


def test_no_travel_routes_remain_visible():
    a = make_route("A", no_travel=10)
    b = make_route("B", low=100)

    assert rank_routes([a, b]) == [b, a]


def test_deterministic_tie_break():
    a = make_route("A", low=100)
    b = make_route("B", low=100)

    assert recommend_route([b, a]) == a
    assert recommend_route([a, b]) == a


@pytest.mark.parametrize(
    "distance",
    [0, -1, float("nan"), float("inf"), None, True],
)
def test_invalid_segment_distance(distance):
    with pytest.raises(ValueError):
        RiskSegment(distance, RiskLevel.LOW)


def test_invalid_segment_risk():
    with pytest.raises(ValueError):
        RiskSegment(10, 99)


@pytest.mark.parametrize(
    "duration",
    [0, -1, float("nan"), float("inf"), None, True],
)
def test_invalid_duration(duration):
    with pytest.raises(ValueError):
        summarize_route(
            "A",
            duration,
            [RiskSegment(10, RiskLevel.LOW)],
        )


def test_empty_segments():
    with pytest.raises(ValueError):
        summarize_route("A", 3600, [])


def test_invalid_route_id():
    with pytest.raises(ValueError):
        summarize_route(
            "",
            3600,
            [RiskSegment(10, RiskLevel.LOW)],
        )


def test_invalid_segment_object():
    with pytest.raises(ValueError):
        summarize_route("A", 3600, [None])


def test_single_route():
    route = make_route("A", low=100)

    assert recommend_route([route]) == route


def test_all_low_risk():
    route = make_route("A", low=100)

    assert route.average_risk == 0
    assert route.is_travel_allowed
