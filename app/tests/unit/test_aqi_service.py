from datetime import datetime, timedelta, timezone

import pandas as pd
import pytest

from app.services.aqi_service import (
    calculate_cpcb_aqi,
    calculate_cpcb_series,
    category_for_aqi,
)


def test_cpcb_category_boundaries():
    assert category_for_aqi(50)[0] == "Good"
    assert category_for_aqi(50.5)[0] == "Satisfactory"
    assert category_for_aqi(51)[0] == "Satisfactory"
    assert category_for_aqi(100)[0] == "Satisfactory"
    assert category_for_aqi(101)[0] == "Moderately polluted"
    assert category_for_aqi(500)[0] == "Severe"
    with pytest.raises(ValueError, match="between 0 and 500"):
        category_for_aqi(501)


@pytest.mark.parametrize(
    ("value", "category", "recommendation"),
    [
        (25, "Good", "Air quality is satisfactory."),
        (75, "Satisfactory", "Sensitive individuals should consider taking precautions."),
        (150, "Moderately polluted", "Reduce prolonged outdoor exertion if you are sensitive."),
        (250, "Poor", "Reduce prolonged outdoor activities."),
        (350, "Very Poor", "Avoid outdoor physical activities."),
        (450, "Severe", "Minimize outdoor exposure and follow official local guidance."),
    ],
)
def test_cpcb_health_recommendations_match_category(value, category, recommendation):
    assert category_for_aqi(value)[0] == category
    assert category_for_aqi(value)[2] == recommendation


def test_cpcb_requires_three_pollutants_including_particulate():
    assert calculate_cpcb_aqi({"no2": 10, "so2": 10, "o3": 10}) is None
    result = calculate_cpcb_aqi({"pm25": 30, "no2": 10, "so2": 10})
    assert result is not None
    assert result.value == 50
    assert result.category == "Good"
    next_breakpoint = calculate_cpcb_aqi({"pm25": 31, "no2": 10, "so2": 10})
    assert next_breakpoint is not None
    assert next_breakpoint.value == 51


@pytest.mark.parametrize("value", [-1, float("nan"), float("inf")])
def test_cpcb_ignores_invalid_pollutant_concentrations(value):
    result = calculate_cpcb_aqi({"pm25": value, "pm10": value, "no2": value, "so2": value})
    assert result is None


def test_cpcb_history_requires_full_averaging_window():
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = []
    for hour in range(24):
        for metric, value in {
            "pm25": 20,
            "pm10": 35,
            "no2": 15,
            "so2": 10,
            "co": 0.4,
            "o3": 20,
        }.items():
            rows.append(
                {
                    "observed_at": start + timedelta(hours=hour),
                    "metric": metric,
                    "value": value,
                    "source_name": "CAMS",
                    "source_type": "model_estimate",
                }
            )
    result = calculate_cpcb_series(pd.DataFrame(rows))
    assert not result.empty
    assert result.iloc[-1]["category"] == "Good"


def test_cpcb_history_does_not_invent_index_from_sparse_rows():
    frame = pd.DataFrame(
        [
            {
                "observed_at": datetime(2025, 1, 1, tzinfo=timezone.utc),
                "metric": metric,
                "value": 20,
                "source_name": "dataset",
                "source_type": "uploaded_dataset",
            }
            for metric in ("pm25", "pm10", "no2", "so2", "co", "o3")
        ]
    )
    assert calculate_cpcb_series(frame).empty


def test_cpcb_history_requires_hourly_coverage_not_dense_subhourly_samples():
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = []
    for minute in range(0, 120, 5):
        for metric, value in {
            "pm25": 20,
            "pm10": 35,
            "no2": 15,
            "so2": 10,
            "co": 0.4,
            "o3": 20,
        }.items():
            rows.append(
                {
                    "observed_at": start + timedelta(minutes=minute),
                    "metric": metric,
                    "value": value,
                    "source_name": "sensor",
                    "source_type": "sensor",
                }
            )
    assert calculate_cpcb_series(pd.DataFrame(rows)).empty


def test_cpcb_series_resamples_dense_input_to_hourly_output():
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = []
    for minute in range(0, 48 * 60, 5):
        for metric, value in {
            "pm25": 20,
            "pm10": 35,
            "no2": 15,
            "so2": 10,
            "co": 0.4,
            "o3": 20,
        }.items():
            rows.append(
                {
                    "observed_at": start + timedelta(minutes=minute),
                    "metric": metric,
                    "value": value,
                    "source_name": "sensor",
                    "source_type": "sensor",
                }
            )
    result = calculate_cpcb_series(pd.DataFrame(rows))
    assert not result.empty
    assert len(result) <= 48


def test_cpcb_series_ignores_pre_averaged_long_period_measurements():
    start = datetime(2025, 1, 1, tzinfo=timezone.utc)
    rows = []
    for hour in range(24):
        for metric, value in {
            "pm25": 20,
            "pm10": 35,
            "no2": 15,
            "so2": 10,
            "co": 0.4,
            "o3": 20,
        }.items():
            rows.append(
                {
                    "observed_at": start + timedelta(hours=hour),
                    "metric": metric,
                    "value": value,
                    "source_name": "dataset",
                    "source_type": "uploaded_dataset",
                    "averaging_period_minutes": 1440,
                }
            )
    assert calculate_cpcb_series(pd.DataFrame(rows)).empty
