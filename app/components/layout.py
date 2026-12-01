"""Shared dashboard presentation helpers."""

from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import streamlit as st

from app.data.models import POLLUTANT_LABELS
from app.utils.datetime_utils import format_utc_timestamp


def page_header(title: str, subtitle: str) -> None:
    """Render a consistent title and subtitle for a dashboard page."""
    st.markdown(
        f'<div class="page-heading"><span class="eyebrow">AIR QUALITY MONITORING</span>'
        f"<h1>{title}</h1><p>{subtitle}</p></div>",
        unsafe_allow_html=True,
    )


def metric_cards(latest: pd.DataFrame) -> None:
    """Render latest pollutant measurements with source and timestamp context."""
    columns = st.columns(3)
    for index, (metric, label) in enumerate(POLLUTANT_LABELS.items()):
        matches = latest[latest["metric"] == metric] if not latest.empty else latest
        with columns[index % 3]:
            if matches.empty:
                st.metric(label, "No data")
                continue
            row = matches.sort_values("observed_at").iloc[-1]
            timestamp = format_utc_timestamp(row["observed_at"])
            st.metric(label, f"{float(row['value']):.2f} {row['unit']}")
            st.caption(f"{row['source_name']} · {timestamp}")


def freshness_label(timestamp: datetime | pd.Timestamp) -> tuple[str, str]:
    """Classify an observation's recency and provide a timestamp description."""
    observed = pd.Timestamp(timestamp)
    if observed.tzinfo is None:
        observed = observed.tz_localize("UTC")
    age = datetime.now(timezone.utc) - observed.to_pydatetime().astimezone(timezone.utc)
    if age.total_seconds() < 0:
        message = f"Observation time is in the future: {format_utc_timestamp(observed)}"
        return "Check timestamp", message
    if age <= pd.Timedelta(hours=3):
        return "Recent", f"Observation time: {format_utc_timestamp(observed)}"
    return "Historical / stale", f"Last observation: {format_utc_timestamp(observed)}"
