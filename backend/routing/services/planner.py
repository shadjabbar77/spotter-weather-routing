"""End-to-end weather-aware truck trip planning."""

from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from .geocoding import NominatimClient
from .valhalla import ValhallaClient
from .checkpoints import generate_checkpoints, VALID_INTERVALS
from .weather import OpenMeteoClient, WeatherUnavailableError
from .risk import calculate_weather_risk, validate_measurement
from .recommendation import (
    RiskSegment,
    summarize_route,
    rank_routes,
    recommend_route,
)


class TripPlanningError(Exception):
    """The requested trip cannot be evaluated."""


class TripPlanner:

    def __init__(
        self,
        geocoder=None,
        router=None,
        weather=None,
    ):
        self.geocoder = geocoder or NominatimClient()
        self.router = router or ValhallaClient()
        self.weather = weather or OpenMeteoClient()

    def plan(
        self,
        origin: str,
        destination: str,
        departure_time: datetime,
        load_lb: float,
        interval_miles: int = 25,
    ) -> dict:

        validate_measurement(load_lb, "Load weight")

        if (
            type(interval_miles) is not int
            or interval_miles not in VALID_INTERVALS
        ):
            raise ValueError("Invalid checkpoint interval.")

        if (
            not isinstance(departure_time, datetime)
            or departure_time.utcoffset() is None
        ):
            raise ValueError("Departure must include a timezone.")

        departure_time = departure_time.astimezone(timezone.utc)
        now = datetime.now(timezone.utc)

        if departure_time < now - timedelta(minutes=1):
            raise TripPlanningError("Departure cannot be in the past.")

        if departure_time > now + timedelta(hours=48):
            raise TripPlanningError(
                "Departure must be within the next 48 hours."
            )

        start = self.geocoder.geocode(origin)
        end = self.geocoder.geocode(destination)

        if start.coordinate == end.coordinate:
            raise TripPlanningError(
                "Origin and destination must differ."
            )

        routes = self.router.get_routes(
            start.coordinate,
            end.coordinate,
        )

        if not routes:
            raise TripPlanningError("No truck routes found.")

        if any(route.distance_miles > 2000 for route in routes):
            raise TripPlanningError(
                "This demo supports routes up to 2,000 miles."
            )

        checkpoint_sets = {
            route.route_id: generate_checkpoints(
                route,
                departure_time,
                interval_miles,
            )
            for route in routes
        }

        coordinates = [
            checkpoint.coordinate
            for checkpoints in checkpoint_sets.values()
            for checkpoint in checkpoints
        ]

        if len(set(coordinates)) > 650:
            raise TripPlanningError(
                "Too many forecast locations. Select a larger interval."
            )

        slider_start = now.replace(
            minute=0,
            second=0,
            microsecond=0,
        )

        latest_arrival = max(
            checkpoints[-1].arrival_time
            for checkpoints in checkpoint_sets.values()
        )

        forecast_end = max(
            latest_arrival,
            slider_start + timedelta(hours=48),
        ) + timedelta(hours=1)

        forecast_days = max(
            3,
            (forecast_end.date() - now.date()).days + 1,
        )

        if forecast_days > 7:
            raise TripPlanningError(
                "Trip exceeds available forecast coverage."
            )

        forecasts = self.weather.get_forecasts(
            coordinates,
            forecast_days=forecast_days,
        )

        summaries = []
        results = []
        warnings = []

        if len(routes) < 3:
            warnings.append(
                f"Routing provider returned only {len(routes)} "
                "distinct route options."
            )

        for route in routes:

            checkpoints = checkpoint_sets[route.route_id]

            evaluated = []
            risk_levels = []

            for checkpoint in checkpoints:

                sample = forecasts[
                    checkpoint.coordinate
                ].at(checkpoint.arrival_time)

                risk = calculate_weather_risk(
                    sample.wind_mph,
                    sample.rain_inches_per_hour,
                    sample.snow_inches_per_hour,
                    load_lb,
                )

                risk_levels.append(risk.overall)

                evaluated.append({
                    "index": checkpoint.index,
                    "lat": checkpoint.coordinate.lat,
                    "lon": checkpoint.coordinate.lon,
                    "distance_miles": checkpoint.distance_miles,
                    "elapsed_seconds": checkpoint.elapsed_seconds,
                    "arrival_time": checkpoint.arrival_time.isoformat(),
                    "weather": {
                        "wind_mph": sample.wind_mph,
                        "rain_in_hr": sample.rain_inches_per_hour,
                        "snow_in_hr": sample.snow_inches_per_hour,
                    },
                    "risk": {
                        "wind": risk.wind.name,
                        "rain": risk.rain.name,
                        "snow": risk.snow.name,
                        "overall": risk.overall.name,
                        "score": int(risk.overall),
                    },
                })

            segments = []
            segment_results = []

            for index in range(len(checkpoints) - 1):

                left = checkpoints[index]
                right = checkpoints[index + 1]

                distance = (
                    right.distance_miles
                    - left.distance_miles
                )

                level = max(
                    risk_levels[index],
                    risk_levels[index + 1],
                )

                segments.append(
                    RiskSegment(distance, level)
                )

                segment_results.append({
                    "start_checkpoint": index,
                    "end_checkpoint": index + 1,
                    "start_mile": left.distance_miles,
                    "end_mile": right.distance_miles,
                    "distance_miles": distance,
                    "risk": level.name,
                    "risk_score": int(level),
                })

            summary = summarize_route(
                route.route_id,
                route.duration_seconds,
                segments,
            )

            summaries.append(summary)

            results.append({
                "route_id": route.route_id,
                "distance_miles": route.distance_miles,
                "duration_seconds": route.duration_seconds,
                "arrival_time": checkpoints[-1].arrival_time.isoformat(),
                "geometry": [
                    [point.lon, point.lat]
                    for point in route.geometry
                ],
                "checkpoints": evaluated,
                "segments": segment_results,
                "summary": {
                    **asdict(summary),
                    "is_travel_allowed": summary.is_travel_allowed,
                },
            })

        recommended = recommend_route(summaries)

        rankings = {
            summary.route_id: index + 1
            for index, summary in enumerate(
                rank_routes(summaries)
            )
        }

        for result in results:
            result["rank"] = rankings[result["route_id"]]
            result["recommended"] = (
                recommended is not None
                and result["route_id"] == recommended.route_id
            )

        results.sort(key=lambda result: result["rank"])

        if recommended is None:
            warnings.append(
                "All evaluated routes contain No Travel conditions."
            )

        # Precompute the 49 hourly heatmap frames.
        # Moving the frontend slider requires no new API calls.

        heatmap_locations = []

        for coordinate, forecast in forecasts.items():

            frames = []

            for hour in range(49):

                timestamp = slider_start + timedelta(hours=hour)

                try:
                    sample = forecast.at(timestamp)

                    risk = calculate_weather_risk(
                        sample.wind_mph,
                        sample.rain_inches_per_hour,
                        sample.snow_inches_per_hour,
                        load_lb,
                    )

                    frames.append({
                        "hour": hour,
                        "wind_mph": sample.wind_mph,
                        "rain_in_hr": sample.rain_inches_per_hour,
                        "snow_in_hr": sample.snow_inches_per_hour,
                        "risk": risk.overall.name,
                        "risk_score": int(risk.overall),
                    })

                except WeatherUnavailableError:
                    frames.append({
                        "hour": hour,
                        "risk": "UNAVAILABLE",
                        "risk_score": None,
                    })

            heatmap_locations.append({
                "lat": coordinate.lat,
                "lon": coordinate.lon,
                "frames": frames,
            })

        return {
            "origin": asdict(start),
            "destination": asdict(end),
            "departure_time": departure_time.isoformat(),
            "load_lb": load_lb,
            "interval_miles": interval_miles,
            "route_count": len(results),
            "recommended_route_id": (
                recommended.route_id
                if recommended else None
            ),
            "routes": results,
            "warnings": warnings,
            "heatmap": {
                "start_time": slider_start.isoformat(),
                "min_hour": 0,
                "max_hour": 48,
                "locations": heatmap_locations,
            },
        }
