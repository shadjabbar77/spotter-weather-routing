"""Weather-aware routing API endpoints."""

import logging

from rest_framework import status
from rest_framework.decorators import (
    api_view,
    permission_classes,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from .serializers import TripPlanSerializer

from django.conf import settings
from rest_framework.decorators import throttle_classes
from .throttles import TripMinuteThrottle, TripDailyThrottle


from .services.planner import (
    TripPlanner,
    TripPlanningError,
)
from .services.geocoding import (
    LocationNotFoundError,
    GeocodingProviderError,
)
from .services.valhalla import RoutingProviderError
from .services.weather import (
    WeatherProviderError,
    WeatherUnavailableError,
)


from .services.weather_quota import WeatherQuotaExceeded


logger = logging.getLogger(__name__)

# Reuse the geocoder instance so cached lookups
# persist between requests within this process.
planner = TripPlanner()


@api_view(["GET"])
@permission_classes([AllowAny])
def health(request):

    return Response({
        "status": "ok",
        "service": "spotter-weather-routing",
    })


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes(
    [TripMinuteThrottle, TripDailyThrottle]
    if settings.TRIP_THROTTLING_ENABLED else []
)
def plan_trip(request):
    if not getattr(settings, "LIVE_TRIP_PLANNING_ENABLED", True):

        return Response(
            {
                "error": "Live trip planning is temporarily unavailable."
            },
            status=503,
        )


    serializer = TripPlanSerializer(data=request.data)

    if not serializer.is_valid():

        return Response(
            {
                "code": "VALIDATION_ERROR",
                "errors": serializer.errors,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    try:

        result = planner.plan(
            **serializer.validated_data
        )

        return Response(result)

    except LocationNotFoundError as exc:

        return Response(
            {
                "code": "LOCATION_NOT_FOUND",
                "message": str(exc),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    except TripPlanningError as exc:

        return Response(
            {
                "code": "TRIP_PLANNING_ERROR",
                "message": str(exc),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    except WeatherQuotaExceeded as exc:

        return Response(
            {
                "code": "WEATHER_QUOTA_EXCEEDED",
                "message": str(exc),
            },
            status=status.HTTP_429_TOO_MANY_REQUESTS,
        )

    except WeatherUnavailableError:

        return Response(
            {
                "code": "FORECAST_UNAVAILABLE",
                "message": (
                    "Weather coverage is incomplete for "
                    "the requested trip. Try another departure time."
                ),
            },
            status=status.HTTP_422_UNPROCESSABLE_ENTITY,
        )

    except (
        GeocodingProviderError,
        RoutingProviderError,
        WeatherProviderError,
    ):

        logger.exception("External provider failure")

        return Response(
            {
                "code": "PROVIDER_UNAVAILABLE",
                "message": (
                    "An external routing or weather service "
                    "is temporarily unavailable."
                ),
            },
            status=status.HTTP_503_SERVICE_UNAVAILABLE,
        )

    except ValueError:

        logger.exception("Invalid trip data")

        return Response(
            {
                "code": "INVALID_TRIP",
                "message": "Unable to evaluate the requested trip.",
            },
            status=status.HTTP_400_BAD_REQUEST,
        )
