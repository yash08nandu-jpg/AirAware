from app.data.providers import open_meteo


def test_provider_records_are_labeled_model_estimates_and_units_normalized(monkeypatch):
    payload = {
        "current": {
            "time": "2026-12-01T13:00",
            "pm2_5": 20,
            "pm10": 30,
            "carbon_monoxide": 1200,
            "nitrogen_dioxide": 10,
            "sulphur_dioxide": 5,
            "ozone": 40,
        },
        "hourly": {
            "time": ["2026-12-01T12:00"],
            "pm2_5": [19],
            "pm10": [29],
            "carbon_monoxide": [1100],
            "nitrogen_dioxide": [9],
            "sulphur_dioxide": [4],
            "ozone": [39],
        },
    }

    def mock_request(url: str, params: dict[str, str], timeout: int) -> dict[str, object]:
        assert url == open_meteo.AIR_QUALITY_URL
        assert params["latitude"] == "28.6"
        assert timeout == 15
        return payload

    monkeypatch.setattr(open_meteo, "_request_json", mock_request)
    records = open_meteo.fetch_air_quality(
        {
            "label": "Delhi, India",
            "country_code": "IN",
            "latitude": 28.6,
            "longitude": 77.2,
        }
    )
    current_co = next(
        record
        for record in records
        if record.metric == "co" and record.source_name.endswith("(current)")
    )
    assert current_co.value == 1.2
    assert current_co.unit == "mg/m³"
    assert current_co.source_type == "model_estimate"
    assert current_co.aqi_standard == "India CPCB"


def test_location_search_rejects_short_query_without_request(monkeypatch):
    def unexpected_request(url: str, params: dict[str, str], timeout: int) -> None:
        raise AssertionError(
            f"Unexpected request to {url} with params {params} and timeout {timeout}."
        )

    monkeypatch.setattr(open_meteo, "_request_json", unexpected_request)
    try:
        open_meteo.search_locations(" ")
    except ValueError as exc:
        assert "at least two characters" in str(exc)
    else:
        raise AssertionError("Invalid location query was accepted.")
