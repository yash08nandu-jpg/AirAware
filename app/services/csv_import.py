"""Validation and normalization for user-uploaded CSV data."""

from __future__ import annotations

import io
import re
from datetime import timezone
from pathlib import Path

import numpy as np
import pandas as pd

from app.data.models import POLLUTANT_UNITS, Observation

MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_UPLOAD_ROWS = 250_000
MAX_OBSERVATIONS = 250_000
_COLUMN_ALIASES = {
    "pm25": ("pm25", "pm2_5", "pm25_ug_m3", "pm2_5_ug_m3", "pm2_5_ugm3"),
    "pm10": ("pm10", "pm10_ug_m3", "pm10_ugm3"),
    "co": ("co_mg_m3", "carbon_monoxide_mg_m3"),
    "no2": ("no2", "nitrogen_dioxide", "no2_ug_m3", "nitrogen_dioxide_ug_m3"),
    "so2": ("so2", "sulphur_dioxide", "sulfur_dioxide", "so2_ug_m3"),
    "o3": ("o3", "ozone", "o3_ug_m3", "ozone_ug_m3"),
}
_UG_CO_ALIASES = {"co_ug_m3", "carbon_monoxide_ug_m3", "co_ugm3"}
_POLLUTANT_COLUMNS = {
    re.sub(r"[^a-z0-9]+", "_", alias.lower()).strip("_"): metric
    for metric, aliases in _COLUMN_ALIASES.items()
    for alias in aliases
}
_POLLUTANT_COLUMNS.update({alias: "co" for alias in _UG_CO_ALIASES})


def _normalize_header(value: object) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(value).strip().lower()).strip("_")


def parse_upload(content: bytes, filename: str) -> tuple[list[Observation], list[str]]:
    """Parse a wide CSV and return normalized records plus non-fatal warnings.

    Required fields: `location`, `observed_at`, and at least one supported pollutant.
    Naive timestamps are interpreted as UTC. CO is canonicalized to mg/m³.
    """
    if not content:
        raise ValueError("The uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValueError("The CSV exceeds the 25 MB upload limit.")
    try:
        frame = pd.read_csv(io.BytesIO(content), nrows=MAX_UPLOAD_ROWS + 1)
    except (
        UnicodeDecodeError,
        pd.errors.EmptyDataError,
        pd.errors.ParserError,
    ) as exc:
        raise ValueError("Could not read the file as a valid UTF-8 CSV.") from exc
    if len(frame) > MAX_UPLOAD_ROWS:
        raise ValueError(f"The CSV exceeds the {MAX_UPLOAD_ROWS:,}-row limit.")
    frame.columns = [_normalize_header(column) for column in frame.columns]
    if frame.columns.duplicated().any():
        raise ValueError("The CSV has duplicate column names after normalization.")
    if {"co", "carbon_monoxide"} & set(frame.columns):
        raise ValueError("CO columns must include units: use 'co_mg_m3' or 'co_ug_m3'.")
    if "location" not in frame.columns:
        raise ValueError("CSV must include a 'location' column.")
    time_column = next(
        (column for column in ("observed_at", "timestamp", "datetime", "time") if column in frame),
        None,
    )
    if time_column is None:
        raise ValueError("CSV must include an 'observed_at' or 'timestamp' column.")
    metric_columns = {
        column: metric for column in frame.columns if (metric := _POLLUTANT_COLUMNS.get(column))
    }
    aqi_column = "aqi" if "aqi" in frame.columns else None
    if not metric_columns and not aqi_column:
        raise ValueError("CSV must include at least one pollutant column or an AQI column.")

    parsed_times = pd.to_datetime(frame[time_column], utc=True, errors="coerce")
    if parsed_times.isna().any():
        bad_count = int(parsed_times.isna().sum())
        raise ValueError(f"{bad_count} row(s) have an invalid observation timestamp.")
    locations = frame["location"].fillna("").astype(str).str.strip()
    if locations.eq("").any():
        raise ValueError("Every row must have a non-empty location.")
    if locations.str.len().gt(200).any():
        raise ValueError("Location names must be no longer than 200 characters.")

    country_codes = frame.get("country_code", pd.Series([None] * len(frame)))

    def optional_numeric(column: str) -> pd.Series:
        raw = frame.get(column, pd.Series([None] * len(frame)))
        parsed = pd.to_numeric(raw, errors="coerce")
        supplied = raw.notna() & raw.astype(str).str.strip().ne("")
        invalid = supplied & parsed.isna()
        if invalid.any():
            row_index = int(invalid[invalid].index[0])
            raise ValueError(f"Row {row_index + 2} has an invalid {column}.")
        return parsed

    latitudes = optional_numeric("latitude")
    longitudes = optional_numeric("longitude")
    standard_values = frame.get("aqi_standard", pd.Series([None] * len(frame)))
    periods = optional_numeric("averaging_period_minutes")
    provenance_column = next(
        (column for column in ("source", "station", "station_name", "site") if column in frame),
        None,
    )
    upload_name = f"CSV upload: {Path(filename).name}"
    observations: list[Observation] = []
    warnings: list[str] = []
    invalid_values = 0
    rows_without_measurement = 0
    aqi_without_standard = False

    for row_index, row in frame.iterrows():
        provenance = (
            str(row[provenance_column]).strip()
            if provenance_column and pd.notna(row[provenance_column])
            else ""
        )
        if len(provenance) > 300:
            raise ValueError(f"Row {row_index + 2} has source metadata that is too long.")
        source_name = f"{upload_name} · {provenance}" if provenance else upload_name
        country_code = country_codes.iloc[row_index]
        country_code = str(country_code).strip().upper() if pd.notna(country_code) else None
        if country_code and not re.fullmatch(r"[A-Z]{2}", country_code):
            raise ValueError(f"Row {row_index + 2} has an invalid country code.")
        latitude = float(latitudes.iloc[row_index]) if pd.notna(latitudes.iloc[row_index]) else None
        longitude = (
            float(longitudes.iloc[row_index]) if pd.notna(longitudes.iloc[row_index]) else None
        )
        if latitude is not None and not -90 <= latitude <= 90:
            raise ValueError(f"Row {row_index + 2} has an invalid latitude.")
        if longitude is not None and not -180 <= longitude <= 180:
            raise ValueError(f"Row {row_index + 2} has an invalid longitude.")
        observed_at = parsed_times.iloc[row_index].to_pydatetime().astimezone(timezone.utc)
        raw_period = periods.iloc[row_index]
        averaging_period = int(raw_period) if pd.notna(raw_period) else None
        if averaging_period is not None and (
            averaging_period != raw_period or not 0 <= averaging_period <= 1440
        ):
            raise ValueError(f"Row {row_index + 2} has an invalid averaging period.")
        row_has_metric = False
        for column, metric in metric_columns.items():
            raw_value = row[column]
            if pd.isna(raw_value) or str(raw_value).strip() == "":
                continue
            try:
                value = float(raw_value)
            except (TypeError, ValueError):
                invalid_values += 1
                continue
            if not np.isfinite(value) or value < 0:
                invalid_values += 1
                continue
            if metric == "co" and column in _UG_CO_ALIASES:
                value /= 1000.0
            observations.append(
                Observation(
                    location=locations.iloc[row_index],
                    country_code=country_code,
                    latitude=latitude,
                    longitude=longitude,
                    source_name=source_name,
                    source_type="uploaded_dataset",
                    observed_at=observed_at,
                    metric=metric,
                    value=value,
                    unit=POLLUTANT_UNITS[metric],
                    averaging_period_minutes=averaging_period,
                )
            )
            row_has_metric = True
        if aqi_column and pd.notna(row[aqi_column]):
            try:
                aqi_value = float(row[aqi_column])
            except (TypeError, ValueError):
                invalid_values += 1
            else:
                if not np.isfinite(aqi_value) or not 0 <= aqi_value <= 1000:
                    invalid_values += 1
                else:
                    standard = standard_values.iloc[row_index]
                    standard = str(standard).strip() if pd.notna(standard) else ""
                    if not standard:
                        aqi_without_standard = True
                    elif len(standard) > 100:
                        raise ValueError(
                            f"Row {row_index + 2} has an AQI standard that is too long."
                        )
                    elif standard == "India CPCB" and aqi_value > 500:
                        invalid_values += 1
                    else:
                        observations.append(
                            Observation(
                                location=locations.iloc[row_index],
                                country_code=country_code,
                                latitude=latitude,
                                longitude=longitude,
                                source_name=source_name,
                                source_type="uploaded_dataset",
                                observed_at=observed_at,
                                metric="aqi",
                                value=aqi_value,
                                unit="index",
                                aqi_standard=standard,
                                averaging_period_minutes=averaging_period,
                            )
                        )
                        row_has_metric = True
        if not row_has_metric:
            rows_without_measurement += 1
        if len(observations) > MAX_OBSERVATIONS:
            raise ValueError(
                f"The CSV expands to more than {MAX_OBSERVATIONS:,} measurement records."
            )

    if invalid_values:
        warnings.append(f"{invalid_values} invalid measurement value(s) were skipped.")
    if rows_without_measurement:
        warnings.append(
            f"{rows_without_measurement} row(s) without a valid measurement were skipped."
        )
    if aqi_without_standard:
        warnings.append(
            "AQI values without an 'aqi_standard' are skipped; AQI scales are not interchangeable."
        )
    if not observations:
        raise ValueError("No valid observations were found in the CSV.")
    return observations, list(dict.fromkeys(warnings))
