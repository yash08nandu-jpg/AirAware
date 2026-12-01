"""Plotly chart builders kept independent from Streamlit page state."""

from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from app.data.models import POLLUTANT_LABELS

_GOOD_LIMITS = {
    "pm25": 30.0,
    "pm10": 50.0,
    "co": 1.0,
    "no2": 40.0,
    "so2": 40.0,
    "o3": 50.0,
}


def build_time_series(
    frame: pd.DataFrame,
    metric: str,
    aggregation: str = "Hourly",
    chart_type: str = "Line",
) -> go.Figure:
    """Create an interactive time-series chart, preserving source identity."""
    if frame.empty:
        return go.Figure()
    data = frame.copy()
    data["observed_at"] = pd.to_datetime(data["observed_at"], utc=True)
    if metric == "aqi":
        time_col, value_col = "observed_at", "aqi"
        title, y_title, series_col = "Air Quality Index", "AQI", "source_name"
    else:
        data = data[data["metric"] == metric].copy()
        if data.empty:
            return go.Figure()
        time_col, value_col = "observed_at", "value"
        title = f"{POLLUTANT_LABELS.get(metric, metric)} concentration"
        y_title, series_col = str(data["unit"].iloc[0]), "source_name"

    interval = {
        "Hourly": "1h",
        "Daily": "1D",
        "Weekly": "1W",
        "Monthly": "1MS",
    }.get(aggregation, "1h")
    series_frames = []
    for source_name, source_data in data.groupby(series_col, dropna=False):
        source_data = source_data.sort_values(time_col).set_index(time_col)
        values = source_data[value_col].resample(interval).mean()
        series_frame = values.rename(value_col).rename_axis(time_col).reset_index()
        series_frame[series_col] = source_name
        series_frames.append(series_frame)
    if not series_frames:
        return go.Figure()
    chart_data = pd.concat(series_frames, ignore_index=True)
    chart_arguments = {
        "x": time_col,
        "y": value_col,
        "color": series_col,
        "title": title,
    }
    if chart_type == "Bar":
        figure = px.bar(chart_data, **chart_arguments)
    else:
        figure = px.line(
            chart_data,
            markers=aggregation == "Hourly",
            **chart_arguments,
        )
    figure.update_layout(
        template="plotly_white",
        margin=dict(l=12, r=12, t=55, b=12),
        xaxis_title="Observation time (UTC)",
        yaxis_title=y_title,
        legend_title="Data source",
    )
    if chart_type == "Bar":
        figure.update_layout(barmode="group")
    else:
        figure.update_traces(connectgaps=False)
    return figure


def build_pollutant_comparison(latest: pd.DataFrame, standard: str | None = None) -> go.Figure:
    """Compare pollutants using a named standard or explicit unit-separated values."""
    if latest.empty:
        return go.Figure()
    data = latest[latest["metric"].isin(_GOOD_LIMITS)].copy()
    if data.empty:
        return go.Figure()
    data = data.sort_values("observed_at").groupby("metric", as_index=False).tail(1)
    data["pollutant"] = data["metric"].map(POLLUTANT_LABELS)
    data["measurement"] = data["value"].map(lambda value: f"{float(value):g}") + " " + data["unit"]
    if standard == "India CPCB":
        good_limits = data["metric"].map(_GOOD_LIMITS)
        data["relative_to_good_limit_pct"] = data["value"] / good_limits * 100
        figure = px.bar(
            data,
            x="pollutant",
            y="relative_to_good_limit_pct",
            color="pollutant",
            hover_data=["measurement", "source_name", "source_type"],
            title="Latest concentrations relative to CPCB Good-category breakpoints",
        )
        y_title = "Percent of pollutant-specific breakpoint"
    else:
        figure = px.bar(
            data,
            x="pollutant",
            y="value",
            color="pollutant",
            facet_col="unit",
            hover_data=["measurement", "source_name", "source_type"],
            title="Latest pollutant concentrations (separate unit scales)",
        )
        figure.update_yaxes(matches=None)
        y_title = "Concentration (faceted by unit)"
    figure.update_layout(
        template="plotly_white",
        showlegend=False,
        xaxis_title="Pollutant",
        yaxis_title=y_title,
        margin=dict(l=12, r=12, t=60, b=12),
    )
    return figure
