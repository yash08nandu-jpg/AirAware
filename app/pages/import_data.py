"""CSV upload and validation page."""

from __future__ import annotations

import hmac
import logging

import pandas as pd
import streamlit as st

from app.services.csv_import import parse_upload
from app.services.dashboard_service import DashboardService

LOGGER = logging.getLogger(__name__)
_CSV_TEMPLATE = (
    "location,observed_at,country_code,latitude,longitude,pm25_ug_m3,pm10_ug_m3,"
    "co_mg_m3,no2_ug_m3,so2_ug_m3,o3_ug_m3,averaging_period_minutes,aqi,aqi_standard\n"
)


def show(service: DashboardService, upload_token: str | None = None) -> None:
    st.title("Import historical data")
    if upload_token:
        with st.form("upload_authorization"):
            supplied_token = st.text_input("Import authorization token", type="password")
            authorized = st.form_submit_button("Unlock CSV import")
        if not st.session_state.get("csv_import_authorized", False):
            if authorized and hmac.compare_digest(supplied_token, upload_token):
                st.session_state["csv_import_authorized"] = True
            elif authorized:
                st.error("The import authorization token is invalid.")
                return
            else:
                st.info("CSV import requires an authorized token.")
                return
    else:
        st.warning(
            "CSV import is not access-controlled. Configure AQI_UPLOAD_TOKEN before "
            "exposing this dashboard to untrusted users."
        )
    st.write(
        "Upload a UTF-8 CSV of measured or dataset observations. Naive timestamps are "
        "interpreted as UTC. Empty pollutant values are treated as missing, not zero."
    )
    st.download_button(
        "Download CSV header template",
        _CSV_TEMPLATE,
        file_name="aqi_observations_template.csv",
        mime="text/csv",
    )
    st.markdown(
        """
Required columns: `location`, `observed_at`, and at least one pollutant.
Supported pollutant headers include `pm25_ug_m3`, `pm10_ug_m3`, `co_mg_m3`,
`no2_ug_m3`, `so2_ug_m3`, and `o3_ug_m3`. A `co_ug_m3` column is also accepted
and converted to mg/m³. Optional columns: `country_code`, `latitude`, `longitude`,
`averaging_period_minutes`, `aqi`, and `aqi_standard`. A missing averaging period is
treated as an instantaneous sample; periods above 60 minutes are excluded from rolling
CPCB AQI calculations. AQI rows without an explicitly named standard are skipped.
        """
    )
    uploaded = st.file_uploader("Choose CSV file", type=["csv"], max_upload_size=25)
    if uploaded is None:
        return
    try:
        observations, warnings = parse_upload(uploaded.getvalue(), uploaded.name)
    except ValueError as exc:
        st.error(str(exc))
        return
    st.success(f"Validated {len(observations):,} observation records.")
    for warning in warnings[:10]:
        st.warning(warning)
    if len(warnings) > 10:
        st.caption(f"{len(warnings) - 10} additional validation warnings.")
    preview = pd.DataFrame(
        [
            {
                "location": item.location,
                "observed_at": item.observed_at,
                "metric": item.metric,
                "value": item.value,
                "unit": item.unit,
                "source_type": item.source_type,
            }
            for item in observations[:20]
        ]
    )
    st.dataframe(preview, use_container_width=True, hide_index=True)
    if st.button("Import validated observations", type="primary"):
        try:
            saved = service.import_observations(observations)
            st.success(f"Imported {saved:,} observation records.")
        except ValueError as exc:
            st.error(str(exc))
        except Exception:
            LOGGER.exception("Could not persist uploaded observations")
            st.error("Could not write imported observations to the database.")
