"""UTC timestamp formatting helpers."""

from datetime import datetime, timezone

import pandas as pd


def format_utc_timestamp(value: datetime | pd.Timestamp | str) -> str:
    """Render a timestamp with an explicit UTC suffix."""
    timestamp = pd.Timestamp(value)
    if timestamp.tzinfo is None:
        timestamp = timestamp.tz_localize("UTC")
    else:
        timestamp = timestamp.tz_convert(timezone.utc)
    return timestamp.strftime("%Y-%m-%d %H:%M UTC")
