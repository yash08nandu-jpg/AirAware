from app.services.csv_import import parse_upload
from app.services.dashboard_service import DashboardService


def test_csv_import_persists_and_retrieves_normalized_observations(repository):
    content = (
        b"location,observed_at,country_code,pm25_ug_m3,co_ug_m3\n"
        b"Delhi,2025-01-31T10:00:00Z,IN,12.5,1200\n"
    )
    observations, warnings = parse_upload(content, "sample.csv")
    service = DashboardService(repository)

    assert not warnings
    assert service.import_observations(observations) == 2
    assert service.list_locations() == ["Delhi"]

    history = service.observations("Delhi", days=7)
    latest = service.latest_observations("Delhi")
    values = dict(zip(history["metric"], history["value"]))
    assert values == {"pm25": 12.5, "co": 1.2}
    assert set(latest["source_type"]) == {"uploaded_dataset"}
