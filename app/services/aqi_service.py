"""India CPCB AQI calculation and transparent historical aggregation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

CPCB_STANDARD = "India CPCB"

# CPCB breakpoints as (concentration low, concentration high, AQI low, AQI high).
_BREAKPOINTS = {
    "pm25": [
        (0, 30, 0, 50),
        (31, 60, 51, 100),
        (61, 90, 101, 200),
        (91, 120, 201, 300),
        (121, 250, 301, 400),
        (251, 500, 401, 500),
    ],
    "pm10": [
        (0, 50, 0, 50),
        (51, 100, 51, 100),
        (101, 250, 101, 200),
        (251, 350, 201, 300),
        (351, 430, 301, 400),
        (431, 600, 401, 500),
    ],
    "no2": [
        (0, 40, 0, 50),
        (41, 80, 51, 100),
        (81, 180, 101, 200),
        (181, 280, 201, 300),
        (281, 400, 301, 400),
        (401, 1000, 401, 500),
    ],
    "so2": [
        (0, 40, 0, 50),
        (41, 80, 51, 100),
        (81, 380, 101, 200),
        (381, 800, 201, 300),
        (801, 1600, 301, 400),
        (1601, 2000, 401, 500),
    ],
    "o3": [
        (0, 50, 0, 50),
        (51, 100, 51, 100),
        (101, 168, 101, 200),
        (169, 208, 201, 300),
        (209, 748, 301, 400),
        (749, 1000, 401, 500),
    ],
    "co": [
        (0, 1.0, 0, 50),
        (1.1, 2.0, 51, 100),
        (2.1, 10.0, 101, 200),
        (10.1, 17.0, 201, 300),
        (17.1, 34.0, 301, 400),
        (34.1, 50.0, 401, 500),
    ],
}
_TWENTY_FOUR_HOUR_METRICS = {"pm25", "pm10", "no2", "so2"}
_EIGHT_HOUR_METRICS = {"co", "o3"}
_CATEGORY_UPPER_BOUNDS = [50, 100, 200, 300, 400, 500]
_CATEGORY_DETAILS = [
    ("Good", "#16a34a", "Air quality is satisfactory."),
    ("Satisfactory", "#84cc16", "Sensitive individuals should consider taking precautions."),
    ("Moderately polluted", "#eab308", "Reduce prolonged outdoor exertion if you are sensitive."),
    ("Poor", "#f97316", "Reduce prolonged outdoor activities."),
    ("Very Poor", "#dc2626", "Avoid outdoor physical activities."),
    ("Severe", "#7f1d1d", "Minimize outdoor exposure and follow official local guidance."),
]
_AQI_SERIES_COLUMNS = [
    "observed_at",
    "aqi",
    "category",
    "color",
    "recommendation",
    "source_name",
    "source_type",
    "standard",
    "origin",
]
_EMPTY_AQI_COLUMNS = [
    "observed_at",
    "aqi",
    "category",
    "source_name",
    "source_type",
]


@dataclass(frozen=True)
class AQIResult:
    value: int
    category: str
    color: str
    recommendation: str
    standard: str = CPCB_STANDARD
    origin: str = "Derived from pollutant concentrations"


def category_for_aqi(value: float) -> tuple[str, str, str]:
    """Return CPCB category, color, and cautious general guidance."""
    if not np.isfinite(value) or not 0 <= value <= 500:
        raise ValueError("India CPCB AQI must be between 0 and 500.")
    for high, details in zip(_CATEGORY_UPPER_BOUNDS, _CATEGORY_DETAILS):
        if value <= high:
            return details
    return _CATEGORY_DETAILS[-1]


def _empty_aqi_series(include_details: bool = False) -> pd.DataFrame:
    """Return an empty frame matching the established AQI-series schema."""
    columns = _AQI_SERIES_COLUMNS if include_details else _EMPTY_AQI_COLUMNS
    return pd.DataFrame(columns=columns)


def _sub_index(metric: str, concentration: float) -> int | None:
    if metric not in _BREAKPOINTS or not np.isfinite(concentration) or concentration < 0:
        return None
    if metric == "co":
        concentration = round(concentration, 1)
    else:
        concentration = int(concentration + 0.5)
    ranges = _BREAKPOINTS[metric]
    for low_concentration, high_concentration, low_aqi, high_aqi in ranges:
        if low_concentration <= concentration <= high_concentration:
            result = (high_aqi - low_aqi) / (high_concentration - low_concentration) * (
                concentration - low_concentration
            ) + low_aqi
            return max(0, min(500, round(result)))
    return 500 if concentration > ranges[-1][1] else 0


def calculate_cpcb_aqi(concentrations: dict[str, float]) -> AQIResult | None:
    """Calculate CPCB AQI from correctly averaged canonical pollutant inputs.

    CPCB index calculation needs at least three valid pollutants, including PM2.5
    or PM10. Callers must supply the standard's required averaging periods.
    """
    sub_indices = {
        metric: _sub_index(metric, float(value))
        for metric, value in concentrations.items()
        if metric in _BREAKPOINTS
    }
    valid = {metric: value for metric, value in sub_indices.items() if value is not None}
    if len(valid) < 3 or not ({"pm25", "pm10"} & valid.keys()):
        return None
    value = max(valid.values())
    category, color, recommendation = category_for_aqi(value)
    return AQIResult(
        value=value,
        category=category,
        color=color,
        recommendation=recommendation,
    )


def calculate_cpcb_series(observations: pd.DataFrame) -> pd.DataFrame:
    """Calculate CPCB AQI series only where required rolling data is available.

    Required windows: 24-hour means with at least 16 samples for PM2.5, PM10,
    NO2, SO2; 8-hour means with at least 8 samples for CO and O3. A window also
    needs adequate time coverage and a recent endpoint. Each source is calculated
    independently to avoid combining unrelated stations/providers.
    """
    required = {"observed_at", "metric", "value"}
    if observations.empty or not required.issubset(observations.columns):
        return _empty_aqi_series()

    frame = observations.copy()
    frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True, errors="coerce")
    frame["value"] = pd.to_numeric(frame["value"], errors="coerce")
    frame = frame.dropna(subset=["observed_at", "value"])
    frame = frame[frame["value"] >= 0]
    if "averaging_period_minutes" in frame:
        supplied_periods = pd.to_numeric(frame["averaging_period_minutes"], errors="coerce")
        frame = frame[supplied_periods.isna() | (supplied_periods <= 60)]
    if frame.empty:
        return _empty_aqi_series()
    if "source_name" not in frame:
        frame["source_name"] = "Unknown source"
    if "source_type" not in frame:
        frame["source_type"] = "provider"

    output: list[dict[str, object]] = []
    for (source_name, source_type), source_frame in frame.groupby(
        ["source_name", "source_type"], dropna=False
    ):
        source_frame = source_frame.sort_values("observed_at")
        grid = pd.date_range(
            source_frame["observed_at"].min().floor("h"),
            source_frame["observed_at"].max().floor("h"),
            freq="h",
        )
        rolling_values: dict[str, np.ndarray] = {}
        positions = pd.Series(np.arange(len(grid), dtype=float), index=grid)
        for metric in _BREAKPOINTS:
            metric_frame = source_frame[source_frame["metric"] == metric]
            if metric_frame.empty:
                continue
            series = (
                metric_frame.set_index("observed_at")["value"].resample("1h").mean().reindex(grid)
            )
            if metric in _TWENTY_FOUR_HOUR_METRICS:
                duration_hours, minimum = 24, 16
            elif metric in _EIGHT_HOUR_METRICS:
                duration_hours, minimum = 8, 8
            else:
                continue
            rolling = series.rolling(window=duration_hours, min_periods=1)
            counts = rolling.count()
            means = series.rolling(window=duration_hours, min_periods=minimum).mean()
            valid_positions = positions.where(series.notna())
            earliest = valid_positions.rolling(window=duration_hours, min_periods=1).min()
            latest = valid_positions.rolling(window=duration_hours, min_periods=1).max()
            span_ok = positions - earliest >= minimum - 1
            freshness_ok = positions - latest <= 2.5
            valid = (counts >= minimum) & span_ok & freshness_ok
            rolling_values[metric] = means.where(valid).to_numpy()

        for index, timestamp in enumerate(grid):
            concentrations: dict[str, float] = {}
            for metric, values in rolling_values.items():
                value = values[index]
                if np.isfinite(value):
                    concentrations[metric] = float(value)
            result = calculate_cpcb_aqi(concentrations)
            if result is None:
                continue
            output.append(
                {
                    "observed_at": timestamp,
                    "aqi": result.value,
                    "category": result.category,
                    "color": result.color,
                    "recommendation": result.recommendation,
                    "source_name": str(source_name),
                    "source_type": str(source_type),
                    "standard": CPCB_STANDARD,
                    "origin": result.origin,
                }
            )
    if not output:
        return _empty_aqi_series(include_details=True)
    return pd.DataFrame(output).sort_values("observed_at").reset_index(drop=True)
