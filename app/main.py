"""Streamlit entry point. Run with `streamlit run app/main.py`."""

from __future__ import annotations

import logging
import sqlite3

import streamlit as st

from app.config.logging_config import configure_logging
from app.config.settings import get_settings
from app.database.repository import ObservationRepository
from app.pages import current_conditions, data_sources, historical_analysis, import_data
from app.services.dashboard_service import DashboardService

LOGGER = logging.getLogger(__name__)

_STYLE = """
<style>
.stApp { background: #f3f7f6; color: #142d2a; }
.block-container { max-width: 1500px; padding: 2rem clamp(1rem, 3vw, 3rem) 3rem; }
.page-heading { padding: .35rem 0 1.35rem; }
.page-heading .eyebrow {
  color: #0f766e; font-size: .73rem; font-weight: 800;
  letter-spacing: .14em; text-transform: uppercase;
}
.page-heading h1 { margin: .35rem 0 .25rem; letter-spacing: -.04em; font-size: 2.2rem; }
.page-heading p { color: #627571; font-size: 1rem; margin-bottom: 0; }
[data-testid="stSidebar"] { background: #eaf1ef; border-right: 1px solid #dce7e4; }
[data-testid="stSidebar"] > div:first-child { padding-top: 1.4rem; }
[data-testid="stSidebar"] [data-testid="stMarkdownContainer"] h2 { color: #123b35; }
[data-testid="stSidebar"] [data-testid="stRadio"] label { font-weight: 600; }
.aqi-card {
  display: flex; flex-direction: column; min-height: 170px; justify-content: center;
  gap: .35rem; padding: 1.25rem 1.4rem; border: 2px solid; border-radius: 20px;
  background: linear-gradient(145deg, #fff 20%, #f8fbfa 100%);
  box-shadow: 0 12px 32px rgba(15, 47, 43, .08);
}
.aqi-card strong { color: var(--aqi-color); font-size: clamp(3rem, 6vw, 4.4rem); line-height: 1; }
.aqi-card .eyebrow { color: #60736f; font-size: .72rem; font-weight: 800;
  letter-spacing: .12em; text-transform: uppercase; }
.aqi-card .category { color: #233d39; font-size: 1.05rem; font-weight: 700; }
.recommendation-card {
  border: 1px solid #dce8e4; border-left: 5px solid var(--aqi-color);
  border-radius: 16px; background: #fff; padding: 1.15rem 1.3rem;
  box-shadow: 0 8px 24px rgba(15, 47, 43, .05);
}
.recommendation-card strong { color: var(--aqi-color); }
div[data-testid="stMetric"] {
  border: 1px solid #e0e9e6; border-radius: 15px; background: #fff;
  padding: .9rem 1rem; box-shadow: 0 6px 18px rgba(15, 47, 43, .035);
}
div[data-testid="stPlotlyChart"] {
  border: 1px solid #e2ebe8; border-radius: 18px; background: #fff;
  padding: .4rem; box-shadow: 0 8px 24px rgba(15, 47, 43, .04);
}
div[data-testid="stButton"] > button, div[data-testid="stFormSubmitButton"] > button {
  border-radius: 10px; font-weight: 700; min-height: 2.7rem;
}
@media (max-width: 768px) {
  .block-container { padding: 1.2rem 1rem 2rem; }
  .page-heading h1 { font-size: 1.8rem; }
  .aqi-card { min-height: 145px; }
}
</style>
"""


def main() -> None:
    st.set_page_config(
        page_title="AirAware · AQI Dashboard",
        page_icon="🌿",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(_STYLE, unsafe_allow_html=True)
    configure_logging()
    try:
        settings = get_settings()
        repository = ObservationRepository(
            settings.database_path,
            max_observations=settings.max_stored_observations,
        )
        repository.initialize()
        dashboard_service = DashboardService(repository, settings.api_timeout_seconds)
    except (OSError, ValueError, RuntimeError, sqlite3.Error):
        LOGGER.exception("Application initialization failed")
        st.error("The dashboard could not initialize. Check configuration and application logs.")
        st.stop()

    st.sidebar.markdown("## 🌿 AirAware")
    st.sidebar.caption("AIR QUALITY MONITORING")
    st.sidebar.divider()
    page = st.sidebar.radio(
        "Dashboard sections",
        [
            "Overview",
            "Live AQI Monitoring",
            "Pollutant Analysis",
            "Historical Trends",
            "Health Recommendations",
            "Import Data",
            "About Project",
        ],
        label_visibility="collapsed",
    )
    st.sidebar.divider()
    st.sidebar.caption(
        "Model estimates and uploaded observations are identified by source. "
        "Air-quality guidance is not medical advice."
    )

    try:
        if page in {
            "Overview",
            "Live AQI Monitoring",
            "Pollutant Analysis",
            "Health Recommendations",
        }:
            current_conditions.show(dashboard_service, section=page)
        elif page == "Historical Trends":
            historical_analysis.show(dashboard_service)
        elif page == "Import Data":
            import_data.show(dashboard_service, settings.upload_token)
        else:
            data_sources.show()
    except Exception:
        LOGGER.exception("Unhandled dashboard page failure")
        st.error("This page could not be displayed. Check application logs and try again.")


if __name__ == "__main__":
    main()
