"""Strict temporal parsing and reviewed normalization shared by preparation modules."""

from datetime import date, datetime, timedelta
from functools import lru_cache
import re
import unicodedata

import pandas as pd


def text(value: object) -> str:
    return unicodedata.normalize("NFKC", str(value or "")).strip()


def label(value: object) -> str:
    return " ".join(text(value).casefold().split())


def city(value: object) -> str:
    normalized = label(value)
    return "panabo city" if normalized in {"panabo", "panabo city", "city of panabo"} else normalized


def barangay(value: object) -> str:
    return re.sub(r"^(?:barangay|brgy\.?)\s+", "", label(value))


def unit(value: object) -> str:
    normalized = label(value)
    return {"pcs": "piece", "pc": "piece", "pieces": "piece", "packs": "pack", "bottles": "bottle"}.get(normalized, normalized)


@lru_cache(maxsize=100_000)
def instant(value: str, source_timezone: str | None = None) -> pd.Timestamp:
    timestamp = pd.Timestamp(value)
    if pd.isna(timestamp):
        raise ValueError("Missing timestamp")
    if timestamp.tzinfo is None:
        if source_timezone is None:
            raise ValueError("Naive timestamp requires an explicit source timezone")
        timestamp = timestamp.tz_localize(source_timezone, ambiguous="raise", nonexistent="raise")
    return timestamp.tz_convert("UTC")


def calendar_date(value: str) -> date:
    result = date.fromisoformat(value)
    if result.isoformat() != value:
        raise ValueError("Expected YYYY-MM-DD calendar date")
    return result


def issue_timestamp(value: datetime | pd.Timestamp) -> pd.Timestamp:
    if not isinstance(value, (datetime, pd.Timestamp)):
        raise ValueError("issue_time must be an aware datetime")
    result = pd.Timestamp(value)
    if result.tzinfo is None or pd.isna(result):
        raise ValueError("issue_time must be an aware datetime")
    return result.tz_convert("UTC")


def history_end(issue: pd.Timestamp) -> date:
    local = issue.tz_convert("Asia/Manila")
    # Inputs use second resolution and end-of-day issuances at 23:59:59.
    return local.date() if (local.hour, local.minute, local.second) == (23, 59, 59) else local.date()-timedelta(days=1)


def active(row: dict, day: date, start: str = "active_from", end: str = "active_until") -> bool:
    return (not row.get(start) or calendar_date(row[start]) <= day) and (not row.get(end) or day <= calendar_date(row[end]))


def frame(rows: list[dict], columns: tuple[str, ...] = ()) -> pd.DataFrame:
    return pd.DataFrame(rows) if rows else pd.DataFrame(columns=list(columns))
