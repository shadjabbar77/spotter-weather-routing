"""Valhalla truck routing API integration."""

import logging
import os
from time import sleep
from dataclasses import dataclass
from math import isfinite

import httpx


class RoutingProviderError(Exception):
    """Routing provider request or response failure."""


@dataclass(frozen=True)
class Coordinate:
    lat: float
    lon: float

    def __post_init__(self):
        for value, limit in (
            (self.lat, 90),
            (self.lon, 180),
        ):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not isfinite(value)
                or abs(value) > limit
            ):
                raise ValueError("Invalid coordinate.")


@dataclass(frozen=True)
class RouteLeg:
    distance_miles: float
    duration_seconds: float
    geometry: tuple[Coordinate, ...]


@dataclass(frozen=True)
class TruckRoute:
    route_id: str
    distance_miles: float
    duration_seconds: float
    geometry: tuple[Coordinate, ...]
    legs: tuple[RouteLeg, ...]


def decode_polyline(
    encoded: str,
    precision: int = 6,
) -> tuple[Coordinate, ...]:
    """Decode Valhalla's encoded route geometry."""

    if not isinstance(encoded, str) or not encoded:
        raise ValueError("Missing route geometry.")

    index = 0
    latitude = 0
    longitude = 0
    coordinates = []
    factor = 10 ** precision

    def read_value():
        nonlocal index
        result = 0
        shift = 0

        while True:
            if index >= len(encoded):
                raise ValueError("Incomplete polyline.")

            value = ord(encoded[index]) - 63
            index += 1

            if not 0 <= value <= 63:
                raise ValueError("Invalid polyline character.")

            result |= (value & 31) << shift

            if value < 32:
                break

            shift += 5

            if shift > 35:
                raise ValueError("Invalid polyline value.")

        return (
            ~(result >> 1)
            if result & 1
            else result >> 1
        )

    while index < len(encoded):
        latitude += read_value()
        longitude += read_value()

        coordinates.append(
            Coordinate(
                latitude / factor,
                longitude / factor,
            )
        )

    if len(coordinates) < 2:
        raise ValueError("Route requires two coordinates.")

    return tuple(coordinates)


def positive_number(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, (int, float))
        or not isfinite(value)
        or value <= 0
    ):
        raise ValueError("Invalid route distance or duration.")

    return float(value)


def parse_trip(trip: dict, route_id: str) -> TruckRoute:
    if trip.get("units") != "miles":
        raise ValueError("Unexpected routing distance units.")

    summary = trip["summary"]
    legs = []
    geometry = []

    for leg in trip["legs"]:
        points = decode_polyline(leg["shape"])
        leg_summary = leg["summary"]

        legs.append(
            RouteLeg(
                distance_miles=positive_number(
                    leg_summary["length"]
                ),
                duration_seconds=positive_number(
                    leg_summary["time"]
                ),
                geometry=points,
            )
        )

        if geometry and geometry[-1] == points[0]:
            geometry.extend(points[1:])
        else:
            geometry.extend(points)

    if not legs or len(geometry) < 2:
        raise ValueError("Route geometry is incomplete.")

    return TruckRoute(
        route_id=route_id,
        distance_miles=positive_number(
            summary["length"]
        ),
        duration_seconds=positive_number(
            summary["time"]
        ),
        geometry=tuple(geometry),
        legs=tuple(legs),
    )


class ValhallaClient:

    def __init__(
        self,
        base_url: str | None = None,
        timeout: float = 60,
        transport=None,
    ):
        self.base_url = (
            base_url
            or os.getenv(
                "VALHALLA_BASE_URL",
                "https://valhalla1.openstreetmap.de",
            )
        ).rstrip("/")

        self.timeout = timeout
        self.transport = transport

    def get_routes(
        self,
        origin: Coordinate,
        destination: Coordinate,
    ) -> list[TruckRoute]:
        if origin == destination:
            raise ValueError("Origin and destination must differ.")

        payload = {
            "locations": [
                {"lat": origin.lat, "lon": origin.lon},
                {"lat": destination.lat, "lon": destination.lon},
            ],
            "costing": "truck",
            "alternates": 2,
            "units": "miles",
        }

        headers = {
            "X-Client-Id": os.getenv(
                "VALHALLA_CLIENT_ID",
                "shadjabbar77-spotter-weather-routing",
            ),
        }

        routes = []
        seen = set()

        def collect_trips(data):
            trips = [data["trip"]]
            trips.extend(
                item["trip"]
                for item in data.get("alternates", [])
            )

            for trip in trips:
                route = parse_trip(
                    trip,
                    f"route-{len(routes) + 1}",
                )

                if route.geometry in seen:
                    continue

                seen.add(route.geometry)
                routes.append(route)

                if len(routes) == 3:
                    break

        try:
            with httpx.Client(
                timeout=self.timeout,
                transport=self.transport,
            ) as client:
                response = client.post(
                    f"{self.base_url}/route",
                    json=payload,
                    headers=headers,
                )

                response.raise_for_status()
                collect_trips(response.json())

                # Only make a bounded fallback request if
                # fewer than three distinct routes are returned.
                if 0 < len(routes) < 3:
                    alternative_payload = {
                        **payload,
                        "costing_options": {
                            "truck": {
                                "use_truck_route": 0.8,
                                "low_class_penalty": 90,
                                "low_class_factor": 2.0,
                            },
                        },
                    }

                    try:
                        sleep(1)

                        response = client.post(
                            f"{self.base_url}/route",
                            json=alternative_payload,
                            headers=headers,
                            timeout=min(self.timeout, 20),
                        )

                        response.raise_for_status()
                        collect_trips(response.json())

                    except (
                        httpx.HTTPError,
                        KeyError,
                        TypeError,
                        ValueError,
                        AttributeError,
                    ):
                        logging.getLogger(__name__).warning(
                            "Optional route alternative request failed."
                        )

                return routes

        except (
            httpx.HTTPError,
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
        ) as exc:
            raise RoutingProviderError(
                "Unable to retrieve valid truck routes."
            ) from exc
