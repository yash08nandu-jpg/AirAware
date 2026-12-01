"""Historical trends and comparisons."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from app.components.layout import page_header
from app.services.aqi_service import (
    CPCB_STANDARD,
    calculate_cpcb_series,
    category_for_aqi,
)
from app.services.dashboard_service import DashboardService
from app.visualization.charts import build_time_series


def show(service: DashboardService) -> None:
    page_header(
        "Historical Trends",
        "Explore observations over time. Gaps remain visible and AQI appears only when supported.",
    )
    locations = service.list_locations()
    if not locations:
        st.info("Import a dataset or fetch a location before exploring history.")
        return
    today = datetime.now(timezone.utc).date()
    controls = st.columns([1.2, 2])
    location = controls[0].selectbox("Location", locations, key="history_location")
    date_range = controls[1].date_input(
        "Date range (UTC)",
        value=(today - timedelta(days=29), today),
        min_value=today - timedelta(days=364),
        max_value=today,
        key="history_date_range",
    )
    if not isinstance(date_range, tuple) or len(date_range) != 2:
        st.info("Select both a start date and an end date.")
        return
    start_date, end_date = date_range
    if end_date < start_date:
        st.warning("The end date must be on or after the start date.")
        return

    chart_controls = st.columns([1, 1, 1])
    aggregation = chart_controls[0].selectbox(
        "Trend interval", ["Hourly", "Daily", "Weekly", "Monthly"]
    )
    chart_type = chart_controls[1].selectbox("Chart type", ["Line", "Bar"])
    metric = chart_controls[2].selectbox(
        "Measure",
        ["aqi", "pm25", "pm10", "co", "no2", "so2", "o3"],
        format_func=lambda value: {
            "aqi": "AQI",
            "pm25": "PM2.5",
            "pm10": "PM10",
            "co": "Carbon monoxide (CO)",
            "no2": "Nitrogen dioxide (NO₂)",
            "so2": "Sulphur dioxide (SO₂)",
            "o3": "Ozone (O₃)",
        }[value],
    )
    query_days = (today - start_date).days + 1
    frame = service.observations(location, days=min(query_days, 365))
    if not frame.empty:
        frame["observed_at"] = pd.to_datetime(frame["observed_at"], utc=True)
        observation_dates = frame["observed_at"].dt.date
        frame = frame[(observation_dates >= start_date) & (observation_dates <= end_date)]
    if frame.empty:
        st.info("No observations are available in this date range.")
        return

    if metric == "aqi":
        all_reported = frame[frame["metric"] == "aqi"].copy()
        cpcb_input = frame[
            (frame["country_code"] == "IN") | (frame["aqi_standard"] == CPCB_STANDARD)
        ]
        derived = calculate_cpcb_series(cpcb_input)
        standards = {
            str(value) if value else "Unspecified scale"
            for value in all_reported["aqi_standard"].tolist()
        }
        if not derived.empty:
            standards.add(CPCB_STANDARD)
        if not standards:
            st.info(
                "No reported AQI or complete CPCB averaging windows are available for this "
                "period. Select a pollutant to view its observations."
            )
            return
        standard_options = sorted(standards)
        default_index = (
            standard_options.index(CPCB_STANDARD) if CPCB_STANDARD in standard_options else 0
        )
        selected_standard = st.selectbox(
            "AQI standard",
            standard_options,
            index=default_index,
            help="Different AQI scales are not directly comparable; select one scale at a time.",
        )
        reported = all_reported[
            all_reported["aqi_standard"].replace("", "Unspecified scale") == selected_standard
        ].copy()
        invalid_cpcb = 0
        if selected_standard == CPCB_STANDARD:
            valid_values = reported["value"].between(0, 500)
            invalid_cpcb = int((~valid_values).sum())
            reported = reported[valid_values]
        if not reported.empty:
            reported["aqi"] = reported["value"]
            reported["category"] = (
                reported["value"].map(lambda value: category_for_aqi(float(value))[0])
                if selected_standard == CPCB_STANDARD
                else "Provider-reported"
            )
            reported["origin"] = "Provider-reported index"
            reported["source_name"] = reported["source_name"].astype(str)
        selected_derived = derived if selected_standard == CPCB_STANDARD else derived.iloc[0:0]
        chart_frame = pd.concat([reported, selected_derived], ignore_index=True, sort=False)
        if invalid_cpcb:
            st.warning(f"{invalid_cpcb} reported CPCB AQI value(s) outside 0–500 were excluded.")
        if chart_frame.empty:
            st.info("No valid AQI observations are available for this standard and period.")
            return
        st.caption(
            "Reported indices retain their declared scale. CPCB values are calculated only "
            "from supported India records with sufficient pollutant coverage."
        )
    else:
        chart_frame = frame[frame["metric"] == metric]
        if chart_frame.empty:
            st.info("No observations exist for this pollutant in the selected period.")
            return

    st.plotly_chart(
        build_time_series(chart_frame, metric, aggregation, chart_type),
        use_container_width=True,
        theme=None,
        key="historical_trend",
    )
    st.dataframe(
        chart_frame.sort_values("observed_at", ascending=False).head(1000),
        use_container_width=True,
        hide_index=True,
    )
