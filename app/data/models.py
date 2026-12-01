"""Shared data models and pollutant metadata."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

POLLUTANT_LABELS = {
    "pm25": "PM2.5",
    "pm10": "PM10",
    "co": "Carbon monoxide (CO)",
    "no2": "Nitrogen dioxide (NO₂)",
    "so2": "Sulphur dioxide (SO₂)",
    "o3": "Ozone (O₃)",
}

POLLUTANT_UNITS = {
    "pm25": "µg/m³",
    "pm10": "µg/m³",
    "co": "mg/m³",
    "no2": "µg/m³",
    "so2": "µg/m³",
    "o3": "µg/m³",
}


@dataclass(frozen=True)
class Observation:
    """Canonical pollutant or reported-AQI record with explicit provenance."""

    location: str
    country_code: str | None
    latitude: float | None
    longitude: float | None
    source_name: str
    source_type: str
    observed_at: datetime
    metric: str
    value: float
    unit: str
    aqi_standard: str | None = None
    averaging_period_minutes: int | None = None
