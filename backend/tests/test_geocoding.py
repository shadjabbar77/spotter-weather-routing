import httpx
import pytest

from routing.services.geocoding import (
    NominatimClient,
    GeocodingProviderError,
    LocationNotFoundError,
)
from routing.services.valhalla import Coordinate


@pytest.fixture(autouse=True)
def reset_throttle(monkeypatch):
    monkeypatch.setattr(
        NominatimClient,
        "_last_request",
        0.0,
    )

    monkeypatch.setattr(
        "routing.services.geocoding.time.sleep",
        lambda seconds: None,
    )


def make_client(payload, status=200):

    def handler(request):
        assert request.method == "GET"
        assert request.url.path == "/search"
        assert request.url.params["format"] == "jsonv2"
        assert request.url.params["limit"] == "1"
        assert request.headers["User-Agent"]

        return httpx.Response(
            status,
            json=payload,
        )

    return NominatimClient(
        base_url="https://geocoding.example.com",
        transport=httpx.MockTransport(handler),
    )


def valid_result():
    return [{
        "display_name": "Chicago, Illinois, USA",
        "lat": "41.8781",
        "lon": "-87.6298",
    }]


def test_successful_geocoding():
    client = make_client(valid_result())

    result = client.geocode("Chicago")

    assert result.query == "Chicago"
    assert result.display_name == "Chicago, Illinois, USA"
    assert result.coordinate == Coordinate(
        41.8781,
        -87.6298,
    )


def test_query_normalization():
    client = make_client(valid_result())

    result = client.geocode("  Chicago   Illinois  ")

    assert result.query == "Chicago Illinois"


def test_location_not_found():
    client = make_client([])

    with pytest.raises(LocationNotFoundError):
        client.geocode("Unknown location")


@pytest.mark.parametrize(
    "query",
    ["", "   ", None, 123, "a" * 251],
)
def test_invalid_query(query):
    client = make_client([])

    with pytest.raises(ValueError):
        client.geocode(query)


@pytest.mark.parametrize(
    "status",
    [400, 403, 429, 500, 503],
)
def test_provider_http_error(status):
    client = make_client(
        {"error": "Provider error"},
        status=status,
    )

    with pytest.raises(GeocodingProviderError):
        client.geocode("Chicago")


@pytest.mark.parametrize(
    "payload",
    [
        {},
        [{}],
        [{"lat": "invalid", "lon": "0",
          "display_name": "Invalid"}],
        [{"lat": "91", "lon": "0",
          "display_name": "Invalid"}],
    ],
)
def test_invalid_provider_response(payload):
    client = make_client(payload)

    with pytest.raises(GeocodingProviderError):
        client.geocode("Chicago")


def test_geocoding_cache():
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(
            200,
            json=valid_result(),
        )

    client = NominatimClient(
        base_url="https://geocoding.example.com",
        transport=httpx.MockTransport(handler),
    )

    first = client.geocode("Chicago")
    second = client.geocode("  Chicago  ")

    assert first == second
    assert len(calls) == 1


def test_provider_timeout():

    def handler(request):
        raise httpx.ReadTimeout(
            "Timeout",
            request=request,
        )

    client = NominatimClient(
        base_url="https://geocoding.example.com",
        transport=httpx.MockTransport(handler),
    )

    with pytest.raises(GeocodingProviderError):
        client.geocode("Chicago")
