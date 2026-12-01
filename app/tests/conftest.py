from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.data.models import Observation
from app.database.repository import ObservationRepository


@pytest.fixture
def repository(tmp_path, monkeypatch):
    """Provide an isolated database with a fixed repository clock."""
    fixed_now = datetime(2025, 1, 31, 12, 0, tzinfo=timezone.utc)

    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            if tz is None:
                return fixed_now.replace(tzinfo=None)
            return fixed_now.astimezone(tz)

    monkeypatch.setattr("app.database.repository.datetime", FixedDateTime)
    repo = ObservationRepository(tmp_path / "test.sqlite3")
    repo.initialize()
    return repo


@pytest.fixture
def sample_observation():
    return Observation(
        location="Delhi, India",
        country_code="IN",
        latitude=28.61,
        longitude=77.21,
        source_name="test dataset",
        source_type="uploaded_dataset",
        observed_at=datetime(2025, 1, 30, 12, 0, tzinfo=timezone.utc),
        metric="pm25",
        value=25.0,
        unit="µg/m³",
    )
