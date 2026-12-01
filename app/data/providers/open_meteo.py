"""Open-Meteo geocoding and air-quality API adapter.

Open-Meteo air-quality values are atmospheric model output, not station readings.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from datetime import datetime, timezone
from typing import TypedDict
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import numpy as np

from app.data.models import Observation

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
HOURLY_FIELDS = {
    "pm2_5": ("pm25", "µg/m³"),
    "pm10": ("pm10", "µg/m³"),
    "carbon_monoxide": ("co", "mg/m³"),
    "nitrogen_dioxide": ("no2", "µg/m³"),
    "sulphur_dioxide": ("so2", "µg/m³"),
    "ozone": ("o3", "µg/m³"),
}
CURRENT_FIELDS = "pm2_5,pm10,carbon_monoxide,nitrogen_dioxide,sulphur_dioxide,ozone"


class ProviderError(RuntimeError):
    """Safe provider failure suitable for user-facing translation."""


class GeocodedLocation(TypedDict):
    """Display-safe location result returned by the public geocoder."""

    name: str
    country: str
    country_code: str | None
    latitude: float
    longitude: float
    admin1: str
    label: str


def _request_json(url: str, params: dict[str, str], timeout: int) -> dict[str, object]:
    request = Request(
        f"{url}?{urlencode(params)}",
        headers={"User-Agent": "AirAware-AQI-Dashboard/1.0"},
    )
    try:
        with urlopen(request, timeout=timeout) as response:
            content = response.read(5_000_001)
        if len(content) > 5_000_000:
            raise ProviderError("The provider response exceeded the size limit.")
        payload = json.loads(content)
    except HTTPError as exc:
        raise ProviderError(f"Air-quality provider returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError) as exc:
        raise ProviderError("Could not reach the air-quality provider.") from exc
    except json.JSONDecodeError as exc:
        raise ProviderError("Air-quality provider returned invalid JSON.") from exc
    if not isinstance(payload, dict):
        raise ProviderError("Air-quality provider returned an unexpected response.")
    if payload.get("error"):
        raise ProviderError(str(payload.get("reason", "Provider request was rejected.")))
    return payload


def search_locations(query: str, timeout: int = 15) -> list[GeocodedLocation]:
    """Search the public geocoder; return the small, display-safe location fields."""
    query = query.strip()
    if len(query) < 2:
        raise ValueError("Enter at least two characters to search for a location.")
    payload = _request_json(
        GEOCODING_URL,
        {"name": query, "count": "8", "language": "en", "format": "json"},
        timeout,
    )
    results = payload.get("results", [])
    if not isinstance(results, list):
        return []
    locations: list[GeocodedLocation] = []
    for row in results:
        if not isinstance(row, dict):
            continue
        try:
            latitude = float(row["latitude"])
            longitude = float(row["longitude"])
        except (KeyError, TypeError, ValueError):
            continue
        if not np.isfinite(latitude) or not np.isfinite(longitude):
            continue
        name = str(row.get("name", "")).strip()
        country = str(row.get("country", "")).strip()
        locations.append(
            {
                "name": name,
                "country": country,
                "country_code": str(row.get("country_code", "")).upper() or None,
                "latitude": latitude,
                "longitude": longitude,
                "admin1": str(row.get("admin1", "")).strip(),
                "label": ", ".join(
                    part for part in (name, str(row.get("admin1", "")).strip(), country) if part
                ),
            }
        )
    return locations


def _build_observation(
    raw_value: object,
    timestamp: object,
    metric: str,
    unit: str,
    location_name: str,
    country_code: object,
    latitude: float,
    longitude: float,
    source_name: str,
    standard: str | None,
) -> Observation | None:
    """Normalize one provider value, skipping missing or malformed measurements."""
    if raw_value is None:
        return None
    try:
        value = float(raw_value)
        observed_at = datetime.fromisoformat(str(timestamp).replace("Z", "+00:00"))
    except (TypeError, ValueError):
        return None
    if not np.isfinite(value) or value < 0:
        return None
    if metric == "co":
        value /= 1000.0
    if observed_at.tzinfo is None:
        observed_at = observed_at.replace(tzinfo=timezone.utc)
    else:
        observed_at = observed_at.astimezone(timezone.utc)
    return Observation(
        location=location_name,
        country_code=str(country_code) if country_code else None,
        latitude=latitude,
        longitude=longitude,
        source_name=source_name,
        source_type="model_estimate",
        observed_at=observed_at,
        metric=metric,
        value=value,
        unit=unit,
        aqi_standard=standard,
    )


def fetch_air_quality(location: Mapping[str, object], timeout: int = 15) -> list[Observation]:
    """Fetch current and recent hourly model estimates and normalize to canonical units."""
    try:
        latitude = float(location["latitude"])
        longitude = float(location["longitude"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("The selected location has invalid coordinates.") from exc
    if not (-90 <= latitude <= 90 and -180 <= longitude <= 180):
        raise ValueError("The selected coordinates are outside valid ranges.")
    payload = _request_json(
        AIR_QUALITY_URL,
        {
            "latitude": str(latitude),
            "longitude": str(longitude),
            "current": CURRENT_FIELDS,
            "hourly": ",".join(HOURLY_FIELDS),
            "past_days": "7",
            "forecast_days": "0",
            "timezone": "UTC",
        },
        timeout,
    )
    location_name = str(location.get("label") or location.get("name") or "Selected location")
    country_code = location.get("country_code")
    standard = "India CPCB" if country_code == "IN" else None
    observations: list[Observation] = []
    hourly = payload.get("hourly", {})
    times = hourly.get("time", []) if isinstance(hourly, dict) else []
    if isinstance(hourly, dict) and isinstance(times, list):
        for field, (metric, unit) in HOURLY_FIELDS.items():
            values = hourly.get(field)
            if not isinstance(values, list):
                continue
            for timestamp, raw_value in zip(times, values):
                observation = _build_observation(
                    raw_value,
                    timestamp,
                    metric,
                    unit,
                    location_name,
                    country_code,
                    latitude,
                    longitude,
                    "Open-Meteo / CAMS model",
                    standard,
                )
                if observation is not None:
                    observations.append(observation)
    current = payload.get("current", {})
    current_time = current.get("time") if isinstance(current, dict) else None
    if isinstance(current, dict) and current_time:
        for field, (metric, unit) in HOURLY_FIELDS.items():
            observation = _build_observation(
                current.get(field),
                current_time,
                metric,
                unit,
                location_name,
                country_code,
                latitude,
                longitude,
                "Open-Meteo / CAMS model (current)",
                standard,
            )
            if observation is not None:
                observations.append(observation)
    if not observations:
        raise ProviderError("The provider returned no valid pollutant observations.")
    return observations
