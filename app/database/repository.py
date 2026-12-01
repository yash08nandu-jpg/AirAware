"""SQLite connection management and observation repository."""

from __future__ import annotations

import logging
import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from app.data.models import Observation

LOGGER = logging.getLogger(__name__)
SCHEMA_VERSION = 2
_ALLOWED_METRICS = {"pm25", "pm10", "co", "no2", "so2", "o3", "aqi"}
_ALLOWED_SOURCES = {"model_estimate", "uploaded_dataset", "sensor", "provider"}

SCHEMA = """
CREATE TABLE IF NOT EXISTS observations (
    id INTEGER PRIMARY KEY,
    location TEXT NOT NULL,
    country_code TEXT,
    latitude REAL,
    longitude REAL,
    source_name TEXT NOT NULL,
    source_type TEXT NOT NULL CHECK (
        source_type IN ('model_estimate', 'uploaded_dataset', 'sensor', 'provider')
    ),
    observed_at TEXT NOT NULL,
    metric TEXT NOT NULL,
    value REAL NOT NULL,
    unit TEXT NOT NULL,
    aqi_standard TEXT NOT NULL DEFAULT '',
    averaging_period_minutes INTEGER,
    imported_at TEXT NOT NULL,
    UNIQUE (location, source_name, observed_at, metric, aqi_standard)
);
CREATE INDEX IF NOT EXISTS idx_observations_location_time
    ON observations(location, observed_at);
CREATE INDEX IF NOT EXISTS idx_observations_location_metric_time
    ON observations(location, metric, observed_at);
"""


def _validate_observation(item: Observation) -> None:
    """Reject records that cannot be safely or consistently persisted."""
    if not item.location.strip() or not item.source_name.strip() or not item.unit.strip():
        raise ValueError("Observation location, source, and unit must not be empty.")
    if len(item.location) > 200 or len(item.source_name) > 500:
        raise ValueError("Observation location or source name is too long.")
    if len(item.unit) > 32 or len(item.aqi_standard or "") > 100:
        raise ValueError("Observation unit or AQI standard is too long.")
    if item.metric not in _ALLOWED_METRICS or item.source_type not in _ALLOWED_SOURCES:
        raise ValueError("Observation metric or source type is unsupported.")
    if not np.isfinite(item.value) or item.value < 0:
        raise ValueError("Observation values must be finite and non-negative.")
    if item.metric == "aqi" and item.aqi_standard == "India CPCB" and item.value > 500:
        raise ValueError("India CPCB AQI must be between 0 and 500.")
    if item.observed_at.tzinfo is None:
        raise ValueError("Observation timestamps must include a timezone.")
    if item.latitude is not None and not -90 <= item.latitude <= 90:
        raise ValueError("Observation latitude is outside valid bounds.")
    if item.longitude is not None and not -180 <= item.longitude <= 180:
        raise ValueError("Observation longitude is outside valid bounds.")
    if item.averaging_period_minutes is not None and not (
        0 <= item.averaging_period_minutes <= 1440
    ):
        raise ValueError("Observation averaging period must be between 0 and 1440 minutes.")


def _database_row(item: Observation, imported_at: str) -> tuple[object, ...]:
    """Convert a validated observation to the SQLite storage representation."""
    return (
        item.location.strip(),
        item.country_code.upper() if item.country_code else None,
        item.latitude,
        item.longitude,
        item.source_name.strip(),
        item.source_type,
        item.observed_at.astimezone(timezone.utc).isoformat(),
        item.metric,
        item.value,
        item.unit,
        item.aqi_standard or "",
        item.averaging_period_minutes,
        imported_at,
    )


class ObservationRepository:
    """Persistence boundary for normalized observations."""

    def __init__(self, database_path: Path | str, max_observations: int = 1_000_000) -> None:
        if max_observations < 1:
            raise ValueError("max_observations must be a positive integer.")
        self.database_path = Path(database_path)
        self.max_observations = max_observations

    def _connect(self) -> sqlite3.Connection:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(str(self.database_path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute("PRAGMA synchronous = NORMAL")
        return connection

    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection, None, None]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def initialize(self) -> None:
        """Create the schema and upgrade unversioned databases to the current version."""
        with self._connection() as connection:
            version = int(connection.execute("PRAGMA user_version").fetchone()[0])
            if version > SCHEMA_VERSION:
                raise RuntimeError(
                    f"Database schema version {version} is newer than supported "
                    f"version {SCHEMA_VERSION}."
                )
            if version == 0:
                exists = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='observations'"
                ).fetchone()
                if exists:
                    columns = {
                        row["name"] for row in connection.execute("PRAGMA table_info(observations)")
                    }
                    if "aqi_standard" not in columns:
                        connection.execute(
                            "ALTER TABLE observations ADD COLUMN aqi_standard "
                            "TEXT NOT NULL DEFAULT ''"
                        )
                    if "averaging_period_minutes" not in columns:
                        connection.execute(
                            "ALTER TABLE observations ADD COLUMN averaging_period_minutes INTEGER"
                        )
                    if "imported_at" not in columns:
                        connection.execute(
                            "ALTER TABLE observations ADD COLUMN imported_at "
                            "TEXT NOT NULL DEFAULT ''"
                        )
                    connection.execute(
                        "UPDATE observations SET aqi_standard = '' WHERE aqi_standard IS NULL"
                    )
                connection.executescript(SCHEMA)
                connection.execute("PRAGMA user_version = 1")
                version = 1
            if version < 2:
                columns = {
                    row["name"] for row in connection.execute("PRAGMA table_info(observations)")
                }
                if "averaging_period_minutes" not in columns:
                    connection.execute(
                        "ALTER TABLE observations ADD COLUMN averaging_period_minutes INTEGER"
                    )
                connection.execute("PRAGMA user_version = 2")

    def save_many(self, observations: list[Observation]) -> int:
        """Insert or replace a batch idempotently; return the number of inputs."""
        if not observations:
            return 0
        for item in observations:
            _validate_observation(item)
        imported_at = datetime.now(timezone.utc).isoformat()
        rows = [_database_row(item, imported_at) for item in observations]
        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            connection.executemany(
                """
                INSERT INTO observations (
                    location, country_code, latitude, longitude, source_name,
                    source_type, observed_at, metric, value, unit, aqi_standard,
                    averaging_period_minutes, imported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(location, source_name, observed_at, metric, aqi_standard)
                DO UPDATE SET
                    country_code=excluded.country_code,
                    latitude=excluded.latitude,
                    longitude=excluded.longitude,
                    source_type=excluded.source_type,
                    value=excluded.value,
                    unit=excluded.unit,
                    averaging_period_minutes=excluded.averaging_period_minutes,
                    imported_at=excluded.imported_at
                """,
                rows,
            )
            total = int(connection.execute("SELECT COUNT(*) FROM observations").fetchone()[0])
            if total > self.max_observations:
                raise ValueError(
                    "Database observation quota reached; contact the operator to "
                    "increase capacity or archive data."
                )
        LOGGER.info("Persisted %d observation records", len(rows))
        return len(rows)

    def list_locations(self) -> list[str]:
        """Return distinct locations in case-insensitive alphabetical order."""
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT DISTINCT location FROM observations ORDER BY location COLLATE NOCASE"
            ).fetchall()
        return [str(row["location"]) for row in rows]

    def load_observations(
        self, location: str, days: int = 30, metric: str | None = None
    ) -> pd.DataFrame:
        """Load bounded history; source/model status and units remain explicit."""
        if not 1 <= days <= 365:
            raise ValueError("History range must be between 1 and 365 days.")
        cutoff = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
        query = """
            SELECT location, country_code, latitude, longitude, source_name,
                   source_type, observed_at, metric, value, unit, aqi_standard,
                   averaging_period_minutes, imported_at
            FROM observations
            WHERE location = ? AND observed_at >= ?
        """
        params: list[object] = [location, cutoff]
        if metric is not None:
            query += " AND metric = ?"
            params.append(metric)
        query += " ORDER BY observed_at"
        with self._connection() as connection:
            frame = pd.read_sql_query(query, connection, params=params)
        if not frame.empty:
            frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True)
        return frame

    def latest_observations(self, location: str) -> pd.DataFrame:
        """Return the latest row per metric and source for a location."""
        with self._connection() as connection:
            frame = pd.read_sql_query(
                """
                SELECT o.location, o.country_code, o.latitude, o.longitude,
                       o.source_name, o.source_type, o.observed_at, o.metric,
                       o.value, o.unit, o.aqi_standard,
                       o.averaging_period_minutes, o.imported_at
                FROM observations o
                JOIN (
                    SELECT source_name, metric, MAX(observed_at) AS latest_at
                    FROM observations
                    WHERE location = ?
                    GROUP BY source_name, metric
                ) latest
                ON o.source_name = latest.source_name
                   AND o.metric = latest.metric
                   AND o.observed_at = latest.latest_at
                WHERE o.location = ?
                ORDER BY o.metric, o.source_name
                """,
                connection,
                params=[location, location],
            )
        if not frame.empty:
            frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True)
        return frame
