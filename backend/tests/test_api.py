from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest

from rest_framework.test import APIClient

from routing.services.planner import TripPlanningError
from routing.services.geocoding import LocationNotFoundError
from routing.services.valhalla import RoutingProviderError
from routing.services.weather import WeatherUnavailableError


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def payload():

    return {
        "origin": "Chicago, Illinois, USA",
        "destination": "Indianapolis, Indiana, USA",
        "departure_time": (
            datetime.now(timezone.utc)
            + timedelta(hours=1)
        ).isoformat(),
        "load_lb": 35000,
        "interval_miles": 25,
    }


def test_health_endpoint(client):

    response = client.get("/api/health/")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_plan_endpoint(client, payload):

    expected = {
        "route_count": 3,
        "recommended_route_id": "route-1",
        "routes": [],
    }

    with patch(
        "routing.views.planner.plan",
        return_value=expected,
    ) as plan:

        response = client.post(
            "/api/trips/plan/",
            payload,
            format="json",
        )

    assert response.status_code == 200
    assert response.json() == expected
    plan.assert_called_once()


@pytest.mark.parametrize(
    "field",
    ["origin", "destination", "departure_time", "load_lb"],
)
def test_required_fields(client, payload, field):

    del payload[field]

    response = client.post(
        "/api/trips/plan/",
        payload,
        format="json",
    )

    assert response.status_code == 400
    assert field in response.json()["errors"]


@pytest.mark.parametrize(
    "field,value",
    [
        ("load_lb", -1),
        ("interval_miles", 15),
        ("departure_time", "invalid"),
        ("origin", ""),
        ("destination", ""),
    ],
)
def test_invalid_fields(client, payload, field, value):

    payload[field] = value

    response = client.post(
        "/api/trips/plan/",
        payload,
        format="json",
    )

    assert response.status_code == 400


def test_same_origin_destination(client, payload):

    payload["destination"] = payload["origin"]

    response = client.post(
        "/api/trips/plan/",
        payload,
        format="json",
    )

    assert response.status_code == 400


@pytest.mark.parametrize(
    "error,expected_status,code",
    [
        (
            LocationNotFoundError("Unknown location"),
            400,
            "LOCATION_NOT_FOUND",
        ),
        (
            TripPlanningError("Invalid trip"),
            400,
            "TRIP_PLANNING_ERROR",
        ),
        (
            RoutingProviderError("Unavailable"),
            503,
            "PROVIDER_UNAVAILABLE",
        ),
        (
            WeatherUnavailableError("Missing weather"),
            422,
            "FORECAST_UNAVAILABLE",
        ),
    ],
)
def test_service_errors(
    client,
    payload,
    error,
    expected_status,
    code,
):

    with patch(
        "routing.views.planner.plan",
        side_effect=error,
    ):

        response = client.post(
            "/api/trips/plan/",
            payload,
            format="json",
        )

    assert response.status_code == expected_status
    assert response.json()["code"] == code


def test_invalid_http_method(client):

    response = client.get("/api/trips/plan/")

    assert response.status_code == 405


def test_live_trip_planning_disabled(client, payload, settings):

    settings.LIVE_TRIP_PLANNING_ENABLED = False

    with patch("routing.views.planner.plan") as planner:

        response = client.post(
            "/api/trips/plan/",
            payload,
            format="json",
        )

        assert response.status_code == 503

        planner.assert_not_called()
