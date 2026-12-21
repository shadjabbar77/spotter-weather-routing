"""Distance-based route checkpoints and estimated arrival times."""

from bisect import bisect_right
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from math import (
    asin, cos, radians, sin, sqrt, isclose
)

from .valhalla import Coordinate, TruckRoute, positive_number


EARTH_RADIUS_MILES = 3958.7613
VALID_INTERVALS = (10, 25, 50)


@dataclass(frozen=True)
class Checkpoint:
    index: int
    coordinate: Coordinate
    distance_miles: float
    elapsed_seconds: float
    arrival_time: datetime


def haversine_miles(
    start: Coordinate,
    end: Coordinate,
) -> float:
    """Calculate great-circle distance in miles."""

    lat1 = radians(start.lat)
    lat2 = radians(end.lat)

    dlat = lat2 - lat1
    dlon = radians(end.lon - start.lon)

    a = (
        sin(dlat / 2) ** 2
        + cos(lat1) * cos(lat2)
        * sin(dlon / 2) ** 2
    )

    return (
        2 * EARTH_RADIUS_MILES
        * asin(sqrt(min(1.0, max(0.0, a))))
    )


def interpolate_coordinate(
    start: Coordinate,
    end: Coordinate,
    fraction: float,
) -> Coordinate:

    longitude_delta = (
        (end.lon - start.lon + 180) % 360
    ) - 180

    longitude = (
        (start.lon + longitude_delta * fraction + 180)
        % 360
    ) - 180

    return Coordinate(
        lat=start.lat + (
            end.lat - start.lat
        ) * fraction,
        lon=longitude,
    )


def build_route_profile(route: TruckRoute):
    """Create cumulative distance and time profiles."""

    if not route.legs:
        raise ValueError("Route has no legs.")

    positive_number(route.distance_miles)
    positive_number(route.duration_seconds)

    coordinates = []
    distances = []
    times = []

    distance_offset = 0.0
    time_offset = 0.0

    for leg in route.legs:

        positive_number(leg.distance_miles)
        positive_number(leg.duration_seconds)

        if len(leg.geometry) < 2:
            raise ValueError("Incomplete leg geometry.")

        if (
            coordinates
            and coordinates[-1] != leg.geometry[0]
        ):
            raise ValueError("Disconnected route legs.")

        cumulative = [0.0]

        for start, end in zip(
            leg.geometry,
            leg.geometry[1:],
        ):
            cumulative.append(
                cumulative[-1]
                + haversine_miles(start, end)
            )

        geometry_distance = cumulative[-1]

        if geometry_distance <= 0:
            raise ValueError(
                "Route geometry has zero length."
            )

        for index, point in enumerate(leg.geometry):

            fraction = (
                cumulative[index] / geometry_distance
            )

            distance = (
                distance_offset
                + fraction * leg.distance_miles
            )

            elapsed = (
                time_offset
                + fraction * leg.duration_seconds
            )

            if distances and distance <= distances[-1]:
                continue

            coordinates.append(point)
            distances.append(distance)
            times.append(elapsed)

        distance_offset += leg.distance_miles
        time_offset += leg.duration_seconds

    # Normalize minor differences between leg totals
    # and provider-reported route totals.
    distances = [
        value / distance_offset * route.distance_miles
        for value in distances
    ]

    times = [
        value / time_offset * route.duration_seconds
        for value in times
    ]

    distances[-1] = route.distance_miles
    times[-1] = route.duration_seconds

    return coordinates, distances, times


def generate_checkpoints(
    route: TruckRoute,
    departure_time: datetime,
    interval_miles: int = 25,
) -> list[Checkpoint]:

    if (
        type(interval_miles) is not int
        or interval_miles not in VALID_INTERVALS
    ):
        raise ValueError(
            "Interval must be 10, 25, or 50 miles."
        )

    if (
        not isinstance(departure_time, datetime)
        or departure_time.utcoffset() is None
    ):
        raise ValueError(
            "Departure time must include a timezone."
        )

    departure_time = departure_time.astimezone(
        timezone.utc
    )

    coordinates, distances, times = (
        build_route_profile(route)
    )

    targets = [0.0]
    next_distance = float(interval_miles)

    while (
        next_distance < route.distance_miles
        and not isclose(
            next_distance,
            route.distance_miles,
            rel_tol=0,
            abs_tol=1e-9,
        )
    ):
        targets.append(next_distance)
        next_distance += interval_miles

    targets.append(route.distance_miles)

    checkpoints = []

    for index, target in enumerate(targets):

        if target == 0:
            point = coordinates[0]
            elapsed = 0.0

        elif target == route.distance_miles:
            point = coordinates[-1]
            elapsed = route.duration_seconds

        else:
            right = bisect_right(distances, target)
            left = right - 1

            fraction = (
                (target - distances[left])
                / (distances[right] - distances[left])
            )

            point = interpolate_coordinate(
                coordinates[left],
                coordinates[right],
                fraction,
            )

            elapsed = (
                times[left]
                + fraction * (
                    times[right] - times[left]
                )
            )

        checkpoints.append(
            Checkpoint(
                index=index,
                coordinate=point,
                distance_miles=target,
                elapsed_seconds=elapsed,
                arrival_time=departure_time + timedelta(
                    seconds=elapsed
                ),
            )
        )

    return checkpoints
