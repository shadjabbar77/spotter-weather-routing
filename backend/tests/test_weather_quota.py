from concurrent.futures import ThreadPoolExecutor

import pytest

from routing.services.weather_quota import (
    WeatherQuota,
    WeatherQuotaExceeded,
)


def test_quota_accepts_available_budget():
    quota = WeatherQuota(limits=((60, 10),))
    quota.reserve(4)
    quota.reserve(6)


def test_quota_rejects_excess_budget():
    quota = WeatherQuota(limits=((60, 10),))
    quota.reserve(10)

    with pytest.raises(WeatherQuotaExceeded):
        quota.reserve(1)


def test_quota_recovers_after_window():
    now = [0]

    quota = WeatherQuota(
        limits=((60, 10),),
        clock=lambda: now[0],
    )

    quota.reserve(10)
    now[0] = 61
    quota.reserve(10)


def test_multiple_windows():
    now = [0]

    quota = WeatherQuota(
        limits=((60, 10), (3600, 15)),
        clock=lambda: now[0],
    )

    quota.reserve(10)
    now[0] = 61

    with pytest.raises(WeatherQuotaExceeded):
        quota.reserve(6)


def test_concurrent_reservations():
    quota = WeatherQuota(limits=((60, 10),))

    def reserve():
        try:
            quota.reserve(1)
            return True
        except WeatherQuotaExceeded:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(
            lambda _: reserve(),
            range(30),
        ))

    assert sum(results) == 10


@pytest.mark.parametrize("units", [0, -1, True, 1.5])
def test_invalid_units(units):
    quota = WeatherQuota()

    with pytest.raises(ValueError):
        quota.reserve(units)


def test_rejected_reservation_not_charged():
    quota = WeatherQuota(limits=((60, 10),))

    with pytest.raises(WeatherQuotaExceeded):
        quota.reserve(11)

    quota.reserve(10)
