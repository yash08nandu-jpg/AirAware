import pytest

from app.services.csv_import import parse_upload


def test_parse_csv_normalizes_supported_pollutants_and_co_units():
    content = (
        b"location,observed_at,country_code,pm25_ug_m3,co_ug_m3\n"
        b"Delhi,2025-01-01T00:00:00Z,IN,12.5,1200\n"
    )
    observations, warnings = parse_upload(content, "readings.csv")
    by_metric = {item.metric: item for item in observations}
    assert by_metric["pm25"].value == 12.5
    assert by_metric["co"].value == 1.2
    assert by_metric["co"].unit == "mg/m³"
    assert not warnings


def test_parse_csv_does_not_import_aqi_without_named_standard():
    content = b"location,observed_at,pm25_ug_m3,aqi\nDelhi,2025-01-01T00:00:00Z,12,80\n"
    observations, warnings = parse_upload(content, "dataset.csv")
    assert [item.metric for item in observations] == ["pm25"]
    assert any("aqi_standard" in warning for warning in warnings)


def test_csv_station_metadata_keeps_sources_separate():
    content = (
        b"location,observed_at,station,pm25_ug_m3\n"
        b"Delhi,2025-01-01T00:00:00Z,Station A,10\n"
        b"Delhi,2025-01-01T00:00:00Z,Station B,20\n"
    )
    observations, _ = parse_upload(content, "stations.csv")
    assert len({item.source_name for item in observations}) == 2


def test_parse_csv_rejects_ambiguous_carbon_monoxide_units():
    with pytest.raises(ValueError, match="must include units"):
        parse_upload(
            b"location,observed_at,co\nDelhi,2025-01-01T00:00:00Z,1.2\n",
            "ambiguous.csv",
        )


def test_parse_csv_skips_cpcb_aqi_above_valid_range():
    observations, warnings = parse_upload(
        b"location,observed_at,aqi,aqi_standard\n"
        b"Delhi,2025-01-01T00:00:00Z,501,India CPCB\n"
        b"Delhi,2025-01-01T01:00:00Z,480,India CPCB\n",
        "aqi.csv",
    )
    assert len(observations) == 1
    assert observations[0].value == 480
    assert warnings


def test_parse_csv_preserves_averaging_period():
    observations, _ = parse_upload(
        b"location,observed_at,pm25_ug_m3,averaging_period_minutes\n"
        b"Delhi,2025-01-01T00:00:00Z,12,1440\n",
        "averaged.csv",
    )
    assert observations[0].averaging_period_minutes == 1440


@pytest.mark.parametrize(
    "column,value",
    [("latitude", "north"), ("longitude", "east"), ("averaging_period_minutes", "daily")],
)
def test_parse_csv_rejects_malformed_optional_numeric_fields(column, value):
    content = (
        f"location,observed_at,pm25_ug_m3,{column}\nDelhi,2025-01-01T00:00:00Z,12,{value}\n"
    ).encode()
    with pytest.raises(ValueError, match=f"invalid {column}"):
        parse_upload(content, "bad.csv")


def test_parse_csv_reports_empty_but_nonzero_byte_file():
    with pytest.raises(ValueError, match="valid UTF-8 CSV"):
        parse_upload(b"\n", "blank.csv")


@pytest.mark.parametrize(
    "content",
    [
        b"",
        b"observed_at,pm25_ug_m3\n2025-01-01,10\n",
        b"location,pm25_ug_m3\nDelhi,10\n",
    ],
)
def test_parse_csv_rejects_missing_required_information(content):
    with pytest.raises(ValueError):
        parse_upload(content, "bad.csv")


def test_parse_csv_rejects_invalid_timestamp():
    with pytest.raises(ValueError, match="invalid observation timestamp"):
        parse_upload(
            b"location,observed_at,pm25_ug_m3\nDelhi,not-a-time,10\n",
            "bad.csv",
        )


def test_parse_csv_skips_missing_and_invalid_pollutant_values_with_warning():
    observations, warnings = parse_upload(
        b"location,observed_at,pm25_ug_m3,pm10_ug_m3\n"
        b"Delhi,2025-01-01T00:00:00Z,12,\n"
        b"Delhi,2025-01-01T01:00:00Z,invalid,20\n",
        "partial.csv",
    )

    assert [(item.metric, item.value) for item in observations] == [
        ("pm25", 12.0),
        ("pm10", 20.0),
    ]
    assert any("invalid measurement value" in warning for warning in warnings)


def test_parse_csv_rejects_non_utf8_input():
    with pytest.raises(ValueError, match="valid UTF-8 CSV"):
        parse_upload(b"\xff\xfe\x00", "not-utf8.csv")


def test_parse_csv_enforces_upload_size_limit(monkeypatch):
    monkeypatch.setattr("app.services.csv_import.MAX_UPLOAD_BYTES", 4)

    with pytest.raises(ValueError, match="25 MB upload limit"):
        parse_upload(b"12345", "large.csv")
