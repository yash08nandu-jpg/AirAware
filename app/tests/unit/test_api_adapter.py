import io
import json
from urllib.error import HTTPError, URLError

import pytest

from app.data.providers import open_meteo
from app.data.providers.open_meteo import ProviderError


@pytest.mark.parametrize(
    ("failure", "message"),
    [
        (URLError("offline"), "Could not reach"),
        (TimeoutError("timed out"), "Could not reach"),
        (HTTPError("https://provider.invalid", 503, "unavailable", None, None), "HTTP 503"),
    ],
)
def test_request_json_translates_network_failures(monkeypatch, failure, message):
    def fail_request(request, timeout):
        assert request.full_url.startswith("https://provider.invalid")
        assert timeout == 2
        raise failure

    monkeypatch.setattr(open_meteo, "urlopen", fail_request)

    with pytest.raises(ProviderError, match=message):
        open_meteo._request_json("https://provider.invalid", {}, timeout=2)


def test_request_json_accepts_mocked_response_and_uses_timeout(monkeypatch):
    seen = {}

    class MockResponse(io.BytesIO):
        def read(self, size):
            seen["read_size"] = size
            return super().read(size)

    def mock_urlopen(request, timeout):
        seen["url"] = request.full_url
        seen["timeout"] = timeout
        return MockResponse(json.dumps({"results": []}).encode())

    monkeypatch.setattr(open_meteo, "urlopen", mock_urlopen)

    result = open_meteo._request_json(
        "https://provider.invalid/search", {"name": "Delhi"}, timeout=7
    )

    assert result == {"results": []}
    assert "name=Delhi" in seen["url"]
    assert seen["timeout"] == 7
    assert seen["read_size"] == 5_000_001


@pytest.mark.parametrize(
    ("body", "message"),
    [
        (b"not-json", "invalid JSON"),
        (b"[]", "unexpected response"),
        (b'{"error": true, "reason": "bad query"}', "bad query"),
    ],
)
def test_request_json_rejects_invalid_provider_responses(monkeypatch, body, message):
    def mock_urlopen(request, timeout):
        assert request.full_url.startswith("https://provider.invalid")
        assert timeout == 2
        return io.BytesIO(body)

    monkeypatch.setattr(open_meteo, "urlopen", mock_urlopen)

    with pytest.raises(ProviderError, match=message):
        open_meteo._request_json("https://provider.invalid", {}, timeout=2)


def test_search_locations_normalizes_results_and_skips_invalid_coordinates(monkeypatch):
    payload = {
        "results": [
            {
                "name": "Delhi",
                "country": "India",
                "country_code": "in",
                "admin1": "Delhi",
                "latitude": "28.6",
                "longitude": "77.2",
            },
            {"name": "Unknown", "latitude": "north", "longitude": 0},
        ]
    }

    def mock_request(url, params, timeout):
        assert url == open_meteo.GEOCODING_URL
        assert params["name"] == "Delhi"
        assert timeout == 15
        return payload

    monkeypatch.setattr(open_meteo, "_request_json", mock_request)

    locations = open_meteo.search_locations("Delhi")

    assert len(locations) == 1
    assert locations[0]["label"] == "Delhi, Delhi, India"
    assert locations[0]["country_code"] == "IN"


def test_fetch_rejects_invalid_coordinates_before_request(monkeypatch):
    def unexpected_request(url, params, timeout):
        raise AssertionError(
            f"Unexpected request to {url} with params {params} and timeout {timeout}."
        )

    monkeypatch.setattr(open_meteo, "_request_json", unexpected_request)

    with pytest.raises(ValueError, match="outside valid ranges"):
        open_meteo.fetch_air_quality({"latitude": 91, "longitude": 0, "label": "Invalid location"})


def test_fetch_fails_when_provider_returns_no_valid_measurements(monkeypatch):
    payload = {
        "hourly": {
            "time": ["not-a-timestamp"],
            "pm2_5": ["not-a-number"],
        }
    }

    def mock_request(url, params, timeout):
        assert url == open_meteo.AIR_QUALITY_URL
        assert {"latitude", "longitude"} <= params.keys()
        assert timeout == 15
        return payload

    monkeypatch.setattr(open_meteo, "_request_json", mock_request)

    with pytest.raises(ProviderError, match="no valid pollutant observations"):
        open_meteo.fetch_air_quality({"latitude": 28.6, "longitude": 77.2, "label": "Delhi"})
