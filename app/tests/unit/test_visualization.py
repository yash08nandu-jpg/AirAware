import numpy as np
import pandas as pd

from app.visualization.charts import build_pollutant_comparison, build_time_series


def test_empty_input_produces_empty_figures():
    assert len(build_time_series(pd.DataFrame(), "pm25").data) == 0
    assert len(build_pollutant_comparison(pd.DataFrame()).data) == 0


def test_time_series_resamples_gaps_and_keeps_source_identity():
    frame = pd.DataFrame(
        [
            {
                "observed_at": "2025-01-01T00:00:00Z",
                "metric": "pm25",
                "value": 10.0,
                "unit": "µg/m³",
                "source_name": "Station A",
            },
            {
                "observed_at": "2025-01-01T02:00:00Z",
                "metric": "pm25",
                "value": 30.0,
                "unit": "µg/m³",
                "source_name": "Station A",
            },
        ]
    )

    figure = build_time_series(frame, "pm25", aggregation="Hourly")

    assert len(figure.data) == 1
    assert figure.data[0].name == "Station A"
    assert figure.data[0].connectgaps is False
    assert np.isnan(figure.data[0].y[1])


def test_time_series_supports_bar_charts_and_multiple_sources():
    frame = pd.DataFrame(
        [
            {
                "observed_at": "2025-01-01T00:00:00Z",
                "metric": "pm10",
                "value": 25.0,
                "unit": "µg/m³",
                "source_name": source,
            }
            for source in ("Station A", "Station B")
        ]
    )

    figure = build_time_series(frame, "pm10", aggregation="Daily", chart_type="Bar")

    assert {trace.name for trace in figure.data} == {"Station A", "Station B"}
    assert figure.layout.barmode == "group"


def test_pollutant_comparison_keeps_units_and_applies_cpcb_breakpoints():
    frame = pd.DataFrame(
        [
            {
                "metric": "pm25",
                "value": 15.0,
                "unit": "µg/m³",
                "source_name": "Station",
                "source_type": "sensor",
                "observed_at": "2025-01-01T00:00:00Z",
            },
            {
                "metric": "co",
                "value": 0.5,
                "unit": "mg/m³",
                "source_name": "Station",
                "source_type": "sensor",
                "observed_at": "2025-01-01T00:00:00Z",
            },
        ]
    )

    regular_figure = build_pollutant_comparison(frame)
    cpcb_figure = build_pollutant_comparison(frame, standard="India CPCB")
    regular_values = sorted(value for trace in regular_figure.data for value in trace.y)
    relative_values = sorted(value for trace in cpcb_figure.data for value in trace.y)

    assert regular_values == [0.5, 15.0]
    assert relative_values == [50.0, 50.0]
