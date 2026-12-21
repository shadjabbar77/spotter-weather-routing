"""Forward geocoding with caching and request throttling."""

import os
import time

from dataclasses import dataclass
from threading import Lock
from functools import lru_cache

import httpx

from .valhalla import Coordinate


class GeocodingProviderError(Exception):
    """Geocoding provider failure."""


class LocationNotFoundError(Exception):
    """No matching location was found."""


@dataclass(frozen=True)
class GeocodedLocation:
    query: str
    display_name: str
    coordinate: Coordinate


class NominatimClient:

    _lock = Lock()
    _last_request = 0.0

    def __init__(
        self,
        base_url=None,
        timeout=30,
        transport=None,
    ):
        self.base_url = (
            base_url
            or os.getenv(
                "NOMINATIM_BASE_URL",
                "https://nominatim.openstreetmap.org",
            )
        ).rstrip("/")

        self.timeout = timeout
        self.transport = transport

        self.user_agent = os.getenv(
            "NOMINATIM_USER_AGENT",
            "SpotterWeatherRoutingAssessment/0.1",
        )

    def geocode(self, query: str) -> GeocodedLocation:

        if not isinstance(query, str):
            raise ValueError("Location must be text.")

        normalized = " ".join(query.split())

        if not normalized:
            raise ValueError("Location is required.")

        if len(normalized) > 250:
            raise ValueError("Location is too long.")

        return self._lookup(normalized)

    @lru_cache(maxsize=512)
    def _lookup(self, query: str) -> GeocodedLocation:

        try:
            with httpx.Client(
                timeout=self.timeout,
                transport=self.transport,
                headers={
                    "User-Agent": self.user_agent,
                    "Accept": "application/json",
                },
            ) as client:

                with NominatimClient._lock:

                    elapsed = (
                        time.monotonic()
                        - NominatimClient._last_request
                    )

                    if elapsed < 1.1:
                        time.sleep(1.1 - elapsed)

                    try:
                        response = client.get(
                            f"{self.base_url}/search",
                            params={
                                "q": query,
                                "format": "jsonv2",
                                "limit": 1,
                            },
                        )
                    finally:
                        NominatimClient._last_request = (
                            time.monotonic()
                        )

                response.raise_for_status()
                results = response.json()

            if not isinstance(results, list):
                raise ValueError("Invalid geocoding response.")

            if not results:
                raise LocationNotFoundError(
                    f"No matching location for: {query}"
                )

            result = results[0]

            return GeocodedLocation(
                query=query,
                display_name=result["display_name"],
                coordinate=Coordinate(
                    lat=float(result["lat"]),
                    lon=float(result["lon"]),
                ),
            )

        except (
            httpx.HTTPError,
            KeyError,
            TypeError,
            ValueError,
        ) as exc:
            raise GeocodingProviderError(
                "Unable to resolve the requested location."
            ) from exc
