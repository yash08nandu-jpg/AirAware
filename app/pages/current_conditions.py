"""Overview, latest AQI, pollutant, and health guidance views."""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd
import streamlit as st

from app.components.layout import freshness_label, metric_cards, page_header
from app.data.providers.open_meteo import ProviderError
from app.services.aqi_service import CPCB_STANDARD, calculate_cpcb_series, category_for_aqi
from app.services.dashboard_service import DashboardService
from app.utils.datetime_utils import format_utc_timestamp
from app.visualization.charts import build_pollutant_comparison

LOGGER = logging.getLogger(__name__)

_PAGE_CONTENT = {
    "Overview": (
        "Air Quality Overview",
        "A clear view of the latest available air-quality information for your locations.",
    ),
    "Live AQI Monitoring": (
        "Latest AQI Monitoring",
        "Latest stored index, source, and observation time. Provider requests are user-triggered.",
    ),
    "Pollutant Analysis": (
        "Pollutant Analysis",
        "Compare the latest pollutant concentrations with their units and source context.",
    ),
    "Health Recommendations": (
        "Health Recommendations",
        "General, category-based guidance. Follow official local advisories.",
    ),
}


@dataclass(frozen=True)
class _AQISummary:
    """Presentation-ready AQI information without altering the stored observation."""

    value: float | None
    category: str
    color: str
    recommendation: str
    standard: str
    source_name: str
    source_type: str
    observed_at: pd.Timestamp | None
    label: str


def _show_location_fetcher(service: DashboardService) -> None:
    with st.expander("Add a location from Open-Meteo"):
        st.caption(
            "Open-Meteo provides atmospheric model estimates (CAMS), not measurements "
            "from a local monitoring station. Requests are made only when you submit."
        )
        with st.form("location_search_form"):
            query = st.text_input("City or place", placeholder="e.g. Delhi")
            search_submitted = st.form_submit_button("Search locations")
        if search_submitted:
            try:
                st.session_state["geocoded_locations"] = service.search_locations(query)
            except (ProviderError, ValueError) as exc:
                st.error(str(exc))
                st.session_state["geocoded_locations"] = []

        locations = st.session_state.get("geocoded_locations", [])
        if locations:
            labels = [str(location["label"]) for location in locations]
            selected_index = st.selectbox(
                "Choose a location", range(len(labels)), format_func=lambda i: labels[i]
            )
            if st.button("Fetch and save model estimates", type="primary"):
                try:
                    count = service.refresh_location(locations[selected_index])
                    st.success(
                        f"Saved {count:,} model-estimate records for "
                        f"{locations[selected_index]['label']}."
                    )
                    st.rerun()
                except (ProviderError, ValueError) as exc:
                    st.error(str(exc))
                except Exception:
                    LOGGER.exception("Unexpected failure fetching air-quality data")
                    st.error("Could not save provider data. Check application logs.")


def _build_aqi_summary(
    reported: pd.Series | None,
    derived: pd.Series | None,
    standard_configured: bool,
) -> _AQISummary:
    if reported is not None:
        value = float(reported["value"])
        standard = str(reported["aqi_standard"] or "Unspecified standard")
        if standard == CPCB_STANDARD:
            try:
                category, color, recommendation = category_for_aqi(value)
            except ValueError:
                category, color, recommendation = (
                    "Invalid CPCB value",
                    "#64748b",
                    "This reported value is outside the India CPCB AQI range.",
                )
        else:
            category, color, recommendation = (
                "Provider-reported",
                "#64748b",
                "Refer to the reporting provider's AQI scale and local health guidance.",
            )
        return _AQISummary(
            value=value,
            category=category,
            color=color,
            recommendation=recommendation,
            standard=standard,
            source_name=str(reported["source_name"]),
            source_type=str(reported["source_type"]),
            observed_at=pd.Timestamp(reported["observed_at"]),
            label="Reported AQI",
        )

    if derived is not None:
        return _AQISummary(
            value=float(derived["aqi"]),
            category=str(derived["category"]),
            color=str(derived["color"]),
            recommendation=str(derived["recommendation"]),
            standard=CPCB_STANDARD,
            source_name=str(derived["source_name"]),
            source_type=str(derived["source_type"]),
            observed_at=pd.Timestamp(derived["observed_at"]),
            label="Derived CPCB AQI",
        )

    return _AQISummary(
        value=None,
        category="Unavailable",
        color="#64748b",
        recommendation=(
            "No AQI is shown because there is no compatible reported index or "
            "sufficiently complete CPCB averaging window. No AQI scale is guessed."
        ),
        standard=CPCB_STANDARD if standard_configured else "Not configured",
        source_name="No compatible AQI source",
        source_type="Unavailable",
        observed_at=None,
        label="AQI unavailable",
    )


def _render_aqi_summary(summary: _AQISummary, location: str, latest: pd.DataFrame) -> None:
    st.subheader("Air quality at a glance")
    columns = st.columns([1.45, 1, 1, 1])
    with columns[0]:
        if summary.value is None:
            st.metric("Air Quality Index", "Unavailable")
        else:
            st.markdown(
                f'<div class="aqi-card" style="--aqi-color:{summary.color};'
                f'border-color:{summary.color}">'
                f'<span class="eyebrow">{summary.label}</span>'
                f"<strong>{summary.value:g}</strong>"
                f'<span class="category">{summary.category}</span></div>',
                unsafe_allow_html=True,
            )
    columns[1].metric("Location", location)
    if summary.observed_at is not None:
        freshness, observation_label = freshness_label(summary.observed_at)
    else:
        freshness, observation_label = "No AQI timestamp", "Waiting for compatible data"
    columns[2].metric("Last updated", format_utc_timestamp(latest["imported_at"].max()))
    columns[3].metric("AQI standard", summary.standard)
    st.caption(
        f"{freshness} · {observation_label} · Source: {summary.source_name} "
        f"({summary.source_type.replace('_', ' ')})"
    )


def _render_recommendation(summary: _AQISummary) -> None:
    st.subheader("Health recommendation")
    if summary.value is None:
        st.info(summary.recommendation)
        return
    st.markdown(
        f'<div class="recommendation-card" style="--aqi-color:{summary.color}">'
        f"<strong>{summary.category}</strong><p>{summary.recommendation}</p></div>",
        unsafe_allow_html=True,
    )
    st.caption(
        f"Based on {summary.label} {summary.value:g} · {summary.standard} · "
        f"{summary.source_name}. General information only, not medical advice."
    )


def _render_pollutants(latest: pd.DataFrame) -> None:
    st.subheader("Latest pollutant concentrations")
    metric_cards(latest)
    st.caption(
        "Units are pollutant-specific. Values can come from different sources; "
        "each card shows its source and observation time."
    )
    configured_standard = (
        CPCB_STANDARD
        if (latest["country_code"] == "IN").any() or (latest["aqi_standard"] == CPCB_STANDARD).any()
        else None
    )
    st.plotly_chart(
        build_pollutant_comparison(latest, configured_standard),
        use_container_width=True,
        theme=None,
        key="pollutant_comparison",
    )


def show(service: DashboardService, section: str = "Overview") -> None:
    """Render one of the dashboard's overview, AQI, pollutant, or guidance sections."""
    title, subtitle = _PAGE_CONTENT.get(section, _PAGE_CONTENT["Overview"])
    page_header(title, subtitle)
    if section in {"Overview", "Live AQI Monitoring"}:
        _show_location_fetcher(service)

    locations = service.list_locations()
    if not locations:
        st.info(
            "No observations are stored yet. Import a reviewed CSV dataset or open "
            "Live AQI Monitoring to search for a location."
        )
        return

    location_key = section.lower().replace(" ", "_")
    selected_location = st.selectbox(
        "Monitored location", locations, key=f"location_{location_key}"
    )
    history = service.observations(selected_location, days=30)
    latest = service.latest_observations(selected_location)
    if latest.empty:
        st.info("There are no observations for this location.")
        return

    reported = latest[latest["metric"] == "aqi"].sort_values("observed_at")
    cpcb_history = history[
        (history["country_code"] == "IN") | (history["aqi_standard"] == CPCB_STANDARD)
    ]
    standard_configured = bool(
        (latest["country_code"] == "IN").any() or (latest["aqi_standard"] == CPCB_STANDARD).any()
    )
    derived = calculate_cpcb_series(cpcb_history)
    summary = _build_aqi_summary(
        reported.iloc[-1] if not reported.empty else None,
        derived.iloc[-1] if not derived.empty else None,
        standard_configured,
    )

    if section in {"Overview", "Live AQI Monitoring"}:
        _render_aqi_summary(summary, selected_location, latest)
    if section in {"Overview", "Health Recommendations"}:
        _render_recommendation(summary)
    if section in {"Overview", "Pollutant Analysis"}:
        _render_pollutants(latest)

    if section == "Overview":
        with st.expander("Recent observation records"):
            display = history.sort_values("observed_at", ascending=False).head(500)
            st.dataframe(display, use_container_width=True, hide_index=True)
