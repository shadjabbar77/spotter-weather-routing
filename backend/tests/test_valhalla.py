import json

import httpx
import pytest

from routing.services.valhalla import (
    Coordinate,
    RoutingProviderError,
    ValhallaClient,
    decode_polyline,
)


ORIGIN = Coordinate(41.8781, -87.6298)
DESTINATION = Coordinate(39.7684, -86.1581)


def encode_points(points):
    result = []
    previous = [0, 0]

    for point in points:
        for index, value in enumerate(point):
            current = round(value * 1_000_000)
            delta = current - previous[index]
            previous[index] = current

            encoded = (
                ~(delta << 1)
                if delta < 0
                else delta << 1
            )

            while encoded >= 32:
                result.append(
                    chr((32 | (encoded & 31)) + 63)
                )
                encoded >>= 5

            result.append(chr(encoded + 63))

    return "".join(result)


def make_trip(offset=0):
    summary = {
        "length": 185 + offset,
        "time": 11000 + offset,
    }

    return {
        "units": "miles",
        "summary": summary,
        "legs": [
            {
                "summary": summary,
                "shape": encode_points([
                    (41.8781, -87.6298),
                    (40.5 + offset / 100, -87.0),
                    (39.7684, -86.1581),
                ]),
            }
        ],
    }


def make_client(payload, status=200):
    def handler(request):
        assert request.method == "POST"
        assert request.url.path == "/route"

        body = json.loads(request.content)

        assert body["costing"] == "truck"
        assert body["alternates"] == 2
        assert body["units"] == "miles"
        assert body["locations"][0]["lat"] == ORIGIN.lat
        assert body["locations"][1]["lon"] == DESTINATION.lon

        return httpx.Response(status, json=payload)

    return ValhallaClient(
        base_url="https://routing.example.com",
        transport=httpx.MockTransport(handler),
    )


def test_decode_polyline():
    points = [
        (41.8781, -87.6298),
        (39.7684, -86.1581),
    ]

    decoded = decode_polyline(encode_points(points))

    assert decoded == (ORIGIN, DESTINATION)


def test_three_distinct_routes():
    client = make_client({
        "trip": make_trip(0),
        "alternates": [
            {"trip": make_trip(1)},
            {"trip": make_trip(2)},
        ],
    })

    routes = client.get_routes(ORIGIN, DESTINATION)

    assert len(routes) == 3
    assert len({r.geometry for r in routes}) == 3
    assert routes[0].route_id == "route-1"
    assert routes[2].route_id == "route-3"


def test_route_metrics():
    client = make_client({"trip": make_trip()})

    route = client.get_routes(ORIGIN, DESTINATION)[0]

    assert route.distance_miles == 185
    assert route.duration_seconds == 11000
    assert route.geometry[0] == ORIGIN
    assert route.geometry[-1] == DESTINATION
    assert len(route.legs) == 1


def test_duplicate_routes_removed():
    client = make_client({
        "trip": make_trip(),
        "alternates": [
            {"trip": make_trip()},
            {"trip": make_trip(1)},
        ],
    })

    assert len(
        client.get_routes(ORIGIN, DESTINATION)
    ) == 2


def test_fewer_than_three_routes():
    client = make_client({"trip": make_trip()})

    assert len(
        client.get_routes(ORIGIN, DESTINATION)
    ) == 1


@pytest.mark.parametrize("status", [400, 429, 500, 503])
def test_provider_http_errors(status):
    client = make_client(
        {"error": "Provider failure"},
        status=status,
    )

    with pytest.raises(RoutingProviderError):
        client.get_routes(ORIGIN, DESTINATION)


def test_missing_trip():
    client = make_client({})

    with pytest.raises(RoutingProviderError):
        client.get_routes(ORIGIN, DESTINATION)


def test_invalid_units():
    trip = make_trip()
    trip["units"] = "kilometers"

    client = make_client({"trip": trip})

    with pytest.raises(RoutingProviderError):
        client.get_routes(ORIGIN, DESTINATION)


def test_identical_origin_destination():
    client = make_client({})

    with pytest.raises(ValueError):
        client.get_routes(ORIGIN, ORIGIN)


@pytest.mark.parametrize(
    "lat,lon",
    [
        (91, 0),
        (-91, 0),
        (0, 181),
        (0, -181),
        (float("nan"), 0),
        (0, float("inf")),
        (True, 0),
    ],
)
def test_invalid_coordinates(lat, lon):
    with pytest.raises(ValueError):
        Coordinate(lat, lon)


@pytest.mark.parametrize(
    "shape",
    ["", "_", None, "?"],
)
def test_invalid_geometry(shape):
    with pytest.raises(ValueError):
        decode_polyline(shape)


def test_provider_timeout():
    def handler(request):
        raise httpx.ReadTimeout(
            "Request timed out",
            request=request,
        )

    client = ValhallaClient(
        base_url="https://routing.example.com",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(RoutingProviderError):
        client.get_routes(ORIGIN, DESTINATION)
