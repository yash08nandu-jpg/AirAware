from datetime import datetime, timezone

import pytest

from app.data.models import Observation
from app.database.repository import ObservationRepository


def test_repository_persists_and_reads_observations(repository, sample_observation):
    assert repository.save_many([sample_observation]) == 1
    assert repository.list_locations() == ["Delhi, India"]
    frame = repository.load_observations("Delhi, India")
    assert len(frame) == 1
    assert frame.iloc[0]["metric"] == "pm25"
    assert frame.iloc[0]["value"] == 25.0
    assert frame.iloc[0]["observed_at"].tzinfo is not None


def test_repository_upsert_is_idempotent_for_unspecified_standard(repository, sample_observation):
    repository.save_many([sample_observation])
    changed = Observation(
        **{
            **sample_observation.__dict__,
            "value": 31.0,
        }
    )
    repository.save_many([changed])
    frame = repository.load_observations("Delhi, India")
    assert len(frame) == 1
    assert frame.iloc[0]["value"] == 31.0


def test_repository_history_range_is_bounded(repository):
    repository.save_many(
        [
            Observation(
                location="Test",
                country_code=None,
                latitude=None,
                longitude=None,
                source_name="test",
                source_type="uploaded_dataset",
                observed_at=datetime(2025, 1, 1, tzinfo=timezone.utc),
                metric="pm10",
                value=42,
                unit="µg/m³",
            )
        ]
    )
    try:
        repository.load_observations("Test", days=500)
    except ValueError as exc:
        assert "between 1 and 365" in str(exc)
    else:
        raise AssertionError("Out-of-range history query was accepted.")


def test_repository_filters_history_by_metric_and_date(repository, sample_observation):
    older = Observation(
        **{
            **sample_observation.__dict__,
            "observed_at": datetime(2024, 12, 1, tzinfo=timezone.utc),
        }
    )
    pm10 = Observation(
        **{
            **sample_observation.__dict__,
            "observed_at": datetime(2025, 1, 29, tzinfo=timezone.utc),
            "metric": "pm10",
            "value": 40.0,
        }
    )
    repository.save_many([older, pm10])

    frame = repository.load_observations("Delhi, India", days=7, metric="pm10")

    assert len(frame) == 1
    assert frame.iloc[0]["metric"] == "pm10"
    assert frame.iloc[0]["value"] == 40.0


def test_repository_surfaces_connection_failures(tmp_path, monkeypatch):
    import sqlite3

    repo = ObservationRepository(tmp_path / "unavailable.sqlite3")

    def fail_connect():
        raise sqlite3.OperationalError("database unavailable")

    monkeypatch.setattr(repo, "_connect", fail_connect)
    with pytest.raises(sqlite3.OperationalError, match="database unavailable"):
        repo.list_locations()


def test_repository_enforces_total_observation_quota_atomically(tmp_path, sample_observation):
    repo = ObservationRepository(tmp_path / "limited.sqlite3", max_observations=1)
    repo.initialize()
    repo.save_many([sample_observation])
    second = Observation(
        location="Different place",
        country_code="IN",
        latitude=28.61,
        longitude=77.21,
        source_name="another source",
        source_type="uploaded_dataset",
        observed_at=datetime.now(timezone.utc),
        metric="pm10",
        value=10,
        unit="µg/m³",
    )
    try:
        repo.save_many([second])
    except ValueError as exc:
        assert "quota reached" in str(exc)
    else:
        raise AssertionError("Observation quota was not enforced.")
    assert repo.list_locations() == ["Delhi, India"]


def test_repository_migrates_unversioned_database(tmp_path):
    import sqlite3

    database_path = tmp_path / "legacy.sqlite3"
    with sqlite3.connect(database_path) as connection:
        connection.execute(
            """
            CREATE TABLE observations (
                id INTEGER PRIMARY KEY,
                location TEXT NOT NULL,
                country_code TEXT,
                latitude REAL,
                longitude REAL,
                source_name TEXT NOT NULL,
                source_type TEXT NOT NULL,
                observed_at TEXT NOT NULL,
                metric TEXT NOT NULL,
                value REAL NOT NULL,
                unit TEXT NOT NULL,
                aqi_standard TEXT,
                UNIQUE(location, source_name, observed_at, metric, aqi_standard)
            )
            """
        )
    repo = ObservationRepository(database_path)
    repo.initialize()
    with sqlite3.connect(database_path) as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        columns = {row[1] for row in connection.execute("PRAGMA table_info(observations)")}
    assert version == 2
    assert "imported_at" in columns
    assert "averaging_period_minutes" in columns
