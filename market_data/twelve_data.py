from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pandas as pd
import requests

BASE_URL = "https://api.twelvedata.com/time_series"
INTERVALS = (
    "1min", "5min", "15min", "30min", "45min",
    "1h", "2h", "4h", "8h", "1day", "1week", "1month",
)
MAX_AGE = {
    "1min": timedelta(minutes=5),
    "5min": timedelta(minutes=15),
    "15min": timedelta(minutes=45),
    "30min": timedelta(minutes=90),
    "45min": timedelta(minutes=135),
    "1h": timedelta(hours=3),
    "2h": timedelta(hours=6),
    "4h": timedelta(hours=12),
    "8h": timedelta(hours=24),
    "1day": timedelta(days=3),
    "1week": timedelta(days=14),
    "1month": timedelta(days=62),
}
NUMERIC_COLUMNS = ("open", "high", "low", "close")


class TwelveDataError(Exception):
    """Safe, user-displayable provider or data-validation error."""


def parse_time_series_payload(payload: dict) -> pd.DataFrame:
    if not isinstance(payload, dict):
        raise TwelveDataError("The provider returned an invalid response.")
    if payload.get("status") == "error" or "code" in payload and "message" in payload:
        message = str(payload.get("message", "Provider request failed."))
        raise TwelveDataError(message[:240])

    values = payload.get("values")
    if not isinstance(values, list) or not values:
        raise TwelveDataError("No candle data was returned for this symbol and interval.")

    frame = pd.DataFrame(values)
    required = {"datetime", *NUMERIC_COLUMNS}
    if not required.issubset(frame.columns):
        raise TwelveDataError("The provider response is missing required OHLC fields.")

    try:
        frame["datetime"] = pd.to_datetime(frame["datetime"], utc=True, errors="raise")
        for column in NUMERIC_COLUMNS:
            frame[column] = pd.to_numeric(frame[column], errors="raise")
    except (TypeError, ValueError, OverflowError) as exc:
        raise TwelveDataError("The provider returned invalid candle values.") from exc

    if frame[list(NUMERIC_COLUMNS)].isna().any().any():
        raise TwelveDataError("The provider returned incomplete OHLC values.")
    if (frame[list(NUMERIC_COLUMNS)] <= 0).any().any():
        raise TwelveDataError("The provider returned non-positive OHLC values.")

    invalid = (
        (frame["high"] < frame["low"])
        | (frame["high"] < frame[["open", "close"]].max(axis=1))
        | (frame["low"] > frame[["open", "close"]].min(axis=1))
    )
    if invalid.any():
        raise TwelveDataError("The provider returned inconsistent OHLC candles.")

    frame = frame.sort_values("datetime").drop_duplicates("datetime").reset_index(drop=True)
    return frame[["datetime", "open", "high", "low", "close"]]


def fetch_time_series(
    symbol: str,
    interval: str,
    api_key: str,
    outputsize: int = 100,
) -> pd.DataFrame:
    if not api_key or not api_key.strip():
        raise TwelveDataError("An API key is required.")
    if interval not in INTERVALS:
        raise TwelveDataError("Unsupported candle interval.")
    if not symbol or "/" not in symbol or len(symbol) > 16:
        raise TwelveDataError("Invalid FX symbol.")
    if not 1 <= outputsize <= 5000:
        raise TwelveDataError("Invalid candle count.")

    params = {
        "symbol": symbol,
        "interval": interval,
        "outputsize": outputsize,
        "timezone": "UTC",
        "apikey": api_key.strip(),
    }
    try:
        response = requests.get(BASE_URL, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except requests.Timeout as exc:
        raise TwelveDataError("The market-data request timed out. Try again later.") from exc
    except requests.HTTPError as exc:
        raise TwelveDataError(f"Provider HTTP error ({exc.response.status_code}).") from exc
    except requests.RequestException as exc:
        raise TwelveDataError("Could not reach the market-data provider.") from exc
    except ValueError as exc:
        raise TwelveDataError("The provider returned unreadable data.") from exc

    return parse_time_series_payload(payload)


def freshness_label(candle_time: pd.Timestamp, interval: str) -> tuple[str, str]:
    if interval not in MAX_AGE:
        return "Unknown", "The interval freshness threshold is not configured."
    timestamp = candle_time.to_pydatetime()
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    age = datetime.now(timezone.utc) - timestamp.astimezone(timezone.utc)
    if age < timedelta(minutes=-2):
        return "Invalid timestamp", "The latest candle is unexpectedly in the future."
    if age > MAX_AGE[interval]:
        return "Older than expected", f"Latest candle is approximately {age} old."
    return "Fresh", f"Latest candle is within the configured {interval} freshness window."
