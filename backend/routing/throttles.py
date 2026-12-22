"""Application-wide request limits for the assessment demo."""

from threading import Lock

from rest_framework.throttling import SimpleRateThrottle


_throttle_lock = Lock()


class GlobalTripThrottle(SimpleRateThrottle):

    def allow_request(self, request, view):
        with _throttle_lock:
            return super().allow_request(request, view)


class TripMinuteThrottle(GlobalTripThrottle):
    scope = "trip_minute"

    def get_cache_key(self, request, view):
        return "spotter_trip_minute_global"


class TripDailyThrottle(GlobalTripThrottle):
    scope = "trip_daily"

    def get_cache_key(self, request, view):
        return "spotter_trip_daily_global"
