"""Source provenance, coverage, and methodology information."""

from __future__ import annotations

import streamlit as st


def show() -> None:
    st.title("About the Project")
    st.caption("Project purpose, data sources, calculation methodology, and limitations.")
    overview = st.columns(3)
    overview[0].metric("Supported pollutants", "6")
    overview[1].metric("AQI standard", "India CPCB")
    overview[2].metric("Local storage", "SQLite")
    st.info(
        "The current MVP uses deterministic CPCB breakpoints; it does not run a machine "
        "learning or generative AI model."
    )
    st.markdown(
        """
### Open-Meteo / CAMS

The optional live-location feature retrieves current and recent hourly pollutant fields
from the [Open-Meteo Air Quality API](https://open-meteo.com/en/docs/air-quality-api).
Its documentation describes current conditions as based on model data. Spatial
resolution varies by CAMS domain and region. These values are **model estimates, not
readings from a local monitoring station**. The app preserves that source type and shows
observation timestamps. Provider availability and geographic coverage are not guaranteed.

### Uploaded CSV data

Uploads are labeled as datasets and associated with the uploaded filename. The dashboard
does not independently certify the dataset's measurement quality or provenance. Use
source metadata from the dataset owner and inspect timestamps, units, averaging periods,
and station coverage before interpreting results.

### AQI calculations

India CPCB categories are configured only for locations whose country code is `IN` or
whose uploaded AQI metadata explicitly names `India CPCB`. Pollutant-derived CPCB AQI
requires valid 24-hour windows (at least 16 hourly observations) for PM2.5, PM10, NO2,
and SO2; CO and O3 use 8-hour windows (at least 8 observations). The calculation needs
at least three pollutant sub-indices, including PM2.5 or PM10. Incomplete windows produce
no derived AQI.

An AQI derived from model estimates is still an estimate and is not an official CPCB
monitoring-station index or an emergency alert. Health recommendations are general
information, not medical advice. Follow official local advisories.
        """
    )
