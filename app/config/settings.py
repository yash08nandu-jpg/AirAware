"""Validated runtime settings."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Validated process configuration used to assemble application services."""

    database_path: Path
    api_timeout_seconds: int = 15
    max_stored_observations: int = 1_000_000
    upload_token: str | None = None
    environment: str = "development"


def get_settings() -> Settings:
    """Load settings from environment variables, with safe local defaults."""
    database_path = Path(
        os.environ.get("AQI_DATABASE_PATH", "data/air_quality.sqlite3")
    ).expanduser()
    try:
        timeout = int(os.environ.get("AQI_API_TIMEOUT_SECONDS", "15"))
    except ValueError as exc:
        raise ValueError("AQI_API_TIMEOUT_SECONDS must be an integer.") from exc
    if not 1 <= timeout <= 120:
        raise ValueError("AQI_API_TIMEOUT_SECONDS must be between 1 and 120.")
    try:
        max_observations = int(os.environ.get("AQI_MAX_STORED_OBSERVATIONS", "1000000"))
    except ValueError as exc:
        raise ValueError("AQI_MAX_STORED_OBSERVATIONS must be an integer.") from exc
    if not 1_000 <= max_observations <= 50_000_000:
        raise ValueError("AQI_MAX_STORED_OBSERVATIONS must be between 1000 and 50000000.")
    environment = os.environ.get("AQI_ENVIRONMENT", "development").strip().lower()
    if environment not in {"development", "test", "production"}:
        raise ValueError("AQI_ENVIRONMENT must be development, test, or production.")
    upload_token = os.environ.get("AQI_UPLOAD_TOKEN") or None
    if environment == "production" and not upload_token:
        raise ValueError("AQI_UPLOAD_TOKEN is required when AQI_ENVIRONMENT=production.")
    return Settings(
        database_path=database_path,
        api_timeout_seconds=timeout,
        max_stored_observations=max_observations,
        upload_token=upload_token,
        environment=environment,
    )
