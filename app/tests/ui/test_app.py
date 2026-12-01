from datetime import datetime, timezone
from pathlib import Path

from streamlit.testing.v1 import AppTest

from app.data.models import Observation
from app.database.repository import ObservationRepository


def test_streamlit_app_loads_without_data_or_network(monkeypatch, tmp_path):
    monkeypatch.setenv("AQI_DATABASE_PATH", str(tmp_path / "dashboard.sqlite3"))
    script = Path(__file__).resolve().parents[3] / "app" / "main.py"
    app = AppTest.from_file(script, default_timeout=10).run()
    assert not app.exception
    assert any("Air Quality Overview" in item.value for item in app.markdown)

    for page in (
        "Live AQI Monitoring",
        "Pollutant Analysis",
        "Historical Trends",
        "Health Recommendations",
        "Import Data",
        "About Project",
    ):
        app.sidebar.radio[0].set_value(page).run()
        assert not app.exception


def test_historical_trends_page_exposes_date_range_filter(monkeypatch, tmp_path):
    database_path = tmp_path / "history.sqlite3"
    monkeypatch.setenv("AQI_DATABASE_PATH", str(database_path))
    repository = ObservationRepository(database_path)
    repository.initialize()
    repository.save_many(
        [
            Observation(
                location="Test City",
                country_code=None,
                latitude=None,
                longitude=None,
                source_name="test dataset",
                source_type="uploaded_dataset",
                observed_at=datetime.now(timezone.utc),
                metric="pm25",
                value=20,
                unit="µg/m³",
            )
        ]
    )
    script = Path(__file__).resolve().parents[3] / "app" / "main.py"
    app = AppTest.from_file(script, default_timeout=10).run()

    app.sidebar.radio[0].set_value("Historical Trends").run()

    assert not app.exception
    assert any(item.label == "Date range (UTC)" for item in app.date_input)


def test_import_page_requires_configured_token(monkeypatch, tmp_path):
    monkeypatch.setenv("AQI_DATABASE_PATH", str(tmp_path / "authorized.sqlite3"))
    monkeypatch.setenv("AQI_UPLOAD_TOKEN", "test-token")
    script = Path(__file__).resolve().parents[3] / "app" / "main.py"
    app = AppTest.from_file(script, default_timeout=10).run()
    app.sidebar.radio[0].set_value("Import Data").run()
    assert len(app.file_uploader) == 0
    app.text_input[0].set_value("test-token")
    app.button[0].click().run()
    assert len(app.file_uploader) == 1
    assert not app.exception
