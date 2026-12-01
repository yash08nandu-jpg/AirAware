import pytest

from app.config.settings import get_settings


def test_production_requires_upload_token(monkeypatch, tmp_path):
    monkeypatch.setenv("AQI_DATABASE_PATH", str(tmp_path / "production.sqlite3"))
    monkeypatch.setenv("AQI_ENVIRONMENT", "production")
    monkeypatch.delenv("AQI_UPLOAD_TOKEN", raising=False)
    with pytest.raises(ValueError, match="AQI_UPLOAD_TOKEN is required"):
        get_settings()


def test_production_loads_configured_upload_token(monkeypatch, tmp_path):
    monkeypatch.setenv("AQI_DATABASE_PATH", str(tmp_path / "production.sqlite3"))
    monkeypatch.setenv("AQI_ENVIRONMENT", "production")
    monkeypatch.setenv("AQI_UPLOAD_TOKEN", "secret-for-test")
    settings = get_settings()
    assert settings.upload_token == "secret-for-test"
    assert settings.environment == "production"


def test_stored_observation_quota_is_validated(monkeypatch):
    monkeypatch.setenv("AQI_MAX_STORED_OBSERVATIONS", "10")
    with pytest.raises(ValueError, match="between 1000"):
        get_settings()
