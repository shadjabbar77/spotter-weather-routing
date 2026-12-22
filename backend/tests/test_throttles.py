from concurrent.futures import ThreadPoolExecutor

import pytest

from django.core.cache import cache
from rest_framework.test import APIRequestFactory

from routing.throttles import (
    TripMinuteThrottle,
    TripDailyThrottle,
)


@pytest.fixture(autouse=True)
def clean_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.mark.parametrize(
    "throttle_class,rate,limit",
    [
        (TripMinuteThrottle, "2/min", 2),
        (TripDailyThrottle, "20/day", 20),
    ],
)
def test_global_request_limit(
    monkeypatch,
    throttle_class,
    rate,
    limit,
):
    monkeypatch.setattr(
        throttle_class,
        "rate",
        rate,
        raising=False,
    )

    request = APIRequestFactory().post(
        "/api/trips/plan/"
    )

    for _ in range(limit):
        assert throttle_class().allow_request(
            request, None
        )

    blocked = throttle_class()

    assert not blocked.allow_request(request, None)
    assert blocked.wait() > 0


def test_concurrent_request_limit(monkeypatch):
    monkeypatch.setattr(
        TripMinuteThrottle,
        "rate",
        "2/min",
        raising=False,
    )

    def attempt(_):
        request = APIRequestFactory().post(
            "/api/trips/plan/"
        )

        return TripMinuteThrottle().allow_request(
            request, None
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(20)))

    assert sum(results) == 2
