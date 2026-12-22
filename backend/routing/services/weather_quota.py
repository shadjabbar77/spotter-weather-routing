"""Conservative process-local weather request budget."""

from collections import deque
from threading import Lock
from time import monotonic


class WeatherQuotaExceeded(Exception):
    """The configured weather request budget is exhausted."""


class WeatherQuota:

    def __init__(self, limits=None, clock=monotonic):
        self.limits = limits or (
            (60, 400),
            (3600, 2000),
            (86400, 4000),
        )

        self.clock = clock
        self.events = deque()
        self.lock = Lock()

    def reserve(self, units):

        if type(units) is not int or units <= 0:
            raise ValueError("Invalid weather quota units.")

        with self.lock:

            now = self.clock()

            longest = max(
                window for window, _ in self.limits
            )

            while self.events:
                if now - self.events[0][0] < longest:
                    break
                self.events.popleft()

            for window, limit in self.limits:

                used = sum(
                    count
                    for timestamp, count in self.events
                    if now - timestamp < window
                )

                if used + units > limit:
                    raise WeatherQuotaExceeded(
                        "Weather request budget reached. "
                        "Try a shorter route, larger sampling "
                        "interval, or try again later."
                    )

            self.events.append((now, units))


weather_quota = WeatherQuota()
