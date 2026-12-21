"""Distance-based route risk summaries and recommendations."""

from dataclasses import dataclass
from math import fsum

from .risk import RiskLevel, validate_measurement


@dataclass(frozen=True)
class RiskSegment:
    distance_miles: float
    risk: RiskLevel

    def __post_init__(self):
        validate_measurement(
            self.distance_miles,
            "Segment distance",
        )

        if self.distance_miles <= 0:
            raise ValueError(
                "Segment distance must be positive."
            )

        if not isinstance(self.risk, RiskLevel):
            raise ValueError("Invalid risk level.")


@dataclass(frozen=True)
class RouteSummary:
    route_id: str
    distance_miles: float
    duration_seconds: float
    low_miles: float
    moderate_miles: float
    high_miles: float
    severe_miles: float
    no_travel_miles: float
    average_risk: float

    @property
    def is_travel_allowed(self) -> bool:
        return self.no_travel_miles == 0

    @property
    def ranking_key(self) -> tuple:
        return (
            self.severe_miles,
            self.high_miles,
            self.average_risk,
            self.duration_seconds,
        )


def summarize_route(
    route_id: str,
    duration_seconds: float,
    segments: list[RiskSegment],
) -> RouteSummary:
    if not isinstance(route_id, str) or not route_id.strip():
        raise ValueError("Route ID is required.")

    validate_measurement(
        duration_seconds,
        "Travel duration",
    )

    if duration_seconds <= 0:
        raise ValueError(
            "Travel duration must be positive."
        )

    if not segments:
        raise ValueError(
            "At least one risk segment is required."
        )

    if any(
        not isinstance(segment, RiskSegment)
        for segment in segments
    ):
        raise ValueError("Invalid route segment.")

    distance = fsum(
        segment.distance_miles
        for segment in segments
    )

    miles_by_risk = {
        level: fsum(
            segment.distance_miles
            for segment in segments
            if segment.risk == level
        )
        for level in RiskLevel
    }

    weighted_risk = fsum(
        segment.distance_miles * int(segment.risk)
        for segment in segments
    )

    return RouteSummary(
        route_id=route_id,
        distance_miles=distance,
        duration_seconds=duration_seconds,
        low_miles=miles_by_risk[RiskLevel.LOW],
        moderate_miles=miles_by_risk[RiskLevel.MODERATE],
        high_miles=miles_by_risk[RiskLevel.HIGH],
        severe_miles=miles_by_risk[RiskLevel.SEVERE],
        no_travel_miles=miles_by_risk[RiskLevel.NO_TRAVEL],
        average_risk=weighted_risk / distance,
    )


def rank_routes(
    routes: list[RouteSummary],
) -> list[RouteSummary]:
    """Rank eligible routes first, then No Travel routes."""

    return sorted(
        routes,
        key=lambda route: (
            not route.is_travel_allowed,
            *route.ranking_key,
            route.route_id,
        ),
    )


def recommend_route(
    routes: list[RouteSummary],
) -> RouteSummary | None:
    """Return the highest-ranked eligible route."""

    eligible_routes = [
        route
        for route in routes
        if route.is_travel_allowed
    ]

    if not eligible_routes:
        return None

    return rank_routes(eligible_routes)[0]
