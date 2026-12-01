"""Use-case boundary for dashboard pages."""

from __future__ import annotations

import pandas as pd

from app.data.models import Observation
from app.data.providers.open_meteo import (
    GeocodedLocation,
    fetch_air_quality,
    search_locations,
)
from app.database.repository import ObservationRepository


class DashboardService:
    """Coordinates providers and persistence without exposing them to page code."""

    def __init__(self, repository: ObservationRepository, api_timeout_seconds: int = 15) -> None:
        self._repository = repository
        self._api_timeout_seconds = api_timeout_seconds

    def list_locations(self) -> list[str]:
        """Return locations that have persisted observations."""
        return self._repository.list_locations()

    def search_locations(self, query: str) -> list[GeocodedLocation]:
        """Search the configured external geocoder."""
        return search_locations(query, self._api_timeout_seconds)

    def refresh_location(self, location: GeocodedLocation) -> int:
        """Fetch, normalize, and persist model-estimated observations."""
        observations = fetch_air_quality(location, self._api_timeout_seconds)
        return self._repository.save_many(observations)

    def observations(self, location: str, days: int = 30) -> pd.DataFrame:
        """Load bounded historical observations for a location."""
        return self._repository.load_observations(location, days=days)

    def latest_observations(self, location: str) -> pd.DataFrame:
        """Load the newest observation per metric and source."""
        return self._repository.latest_observations(location)

    def import_observations(self, observations: list[Observation]) -> int:
        """Persist validated upload records through the shared repository path."""
        return self._repository.save_many(observations)
