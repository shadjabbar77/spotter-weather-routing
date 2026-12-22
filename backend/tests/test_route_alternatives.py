import json

import httpx
import pytest

from routing.services.valhalla import (
    Coordinate,
    RoutingProviderError,
    ValhallaClient,
)


ORIGIN = Coordinate(41.8781, -87.6298)
DESTINATION = Coordinate(39.7684, -86.1581)


def trip(shape):
    summary = {
        "length": 100.0,
        "time": 7200.0,
    }

    return {
        "units": "miles",
        "summary": summary,
        "legs": [
            {
                "shape": shape,
                "summary": summary,
            }
        ],
    }


def response_for(*shapes):
    return httpx.Response(
        200,
        json={
            "trip": trip(shapes[0]),
            "alternates": [
                {"trip": trip(shape)}
                for shape in shapes[1:]
            ],
        },
    )


@pytest.fixture(autouse=True)
def skip_request_delay(monkeypatch):
    monkeypatch.setattr(
        "routing.services.valhalla.sleep",
        lambda seconds: None,
    )


def make_client(responses):
    requests = []

    def handler(request):
        requests.append(json.loads(request.content))
        return responses[len(requests) - 1]

    client = ValhallaClient(
        transport=httpx.MockTransport(handler),
    )

    return client, requests


def test_three_initial_routes_need_no_fallback():
    client, requests = make_client([
        response_for("??AA", "??CA", "??EA"),
    ])

    routes = client.get_routes(ORIGIN, DESTINATION)

    assert len(routes) == 3
    assert len(requests) == 1
    assert requests[0]["alternates"] == 2


def test_fallback_supplies_third_distinct_route():
    client, requests = make_client([
        response_for("??AA", "??CA"),
        response_for("??AA", "??EA"),
    ])

    routes = client.get_routes(ORIGIN, DESTINATION)

    assert len(routes) == 3
    assert len(requests) == 2
    assert len({route.geometry for route in routes}) == 3

    assert [route.route_id for route in routes] == [
        "route-1",
        "route-2",
        "route-3",
    ]

    assert requests[1]["costing"] == "truck"
    assert "truck" in requests[1]["costing_options"]


def test_fallback_never_fabricates_duplicate_routes():
    client, requests = make_client([
        response_for("??AA"),
        response_for("??AA"),
    ])

    routes = client.get_routes(ORIGIN, DESTINATION)

    assert len(routes) == 1
    assert len(requests) == 2


def test_failed_fallback_preserves_valid_routes():
    client, requests = make_client([
        response_for("??AA", "??CA"),
        httpx.Response(429),
    ])

    routes = client.get_routes(ORIGIN, DESTINATION)

    assert len(routes) == 2
    assert len(requests) == 2


def test_initial_provider_failure_does_not_retry():
    client, requests = make_client([
        httpx.Response(429),
    ])

    with pytest.raises(RoutingProviderError):
        client.get_routes(ORIGIN, DESTINATION)

    assert len(requests) == 1
