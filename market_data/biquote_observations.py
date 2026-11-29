"""Read-only live market observations from the experimental BiQuote public API.

This module is deliberately isolated from the historical indicators and paper-study
modules. It does not generate trading instructions or feed automated decisions.
"""
from datetime import datetime, timezone
import math
from typing import Any, Iterable

import requests


BASE_URL = "https://biquote.io"
DEFAULT_SYMBOLS = ("EURUSD", "GBPUSD", "USDJPY", "XAUUSD", "XAGUSD")


class BiQuoteDataError(RuntimeError):
    """Raised when the public observation provider cannot be read safely."""


def _positive_number(value: Any, field: str, symbol: str) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise BiQuoteDataError(f"{symbol}: invalid {field}") from exc
    if not math.isfinite(number) or number <= 0:
        raise BiQuoteDataError(f"{symbol}: invalid {field}")
    return number


def normalize_quote(payload: dict[str, Any], requested_symbol: str) -> dict[str, Any]:
    """Validate one provider quote and return a display-only observation."""
    if not isinstance(payload, dict):
        raise BiQuoteDataError(f"{requested_symbol}: response was not an object")

    symbol = str(payload.get("symbol", requested_symbol)).upper()
    if symbol != requested_symbol:
        raise BiQuoteDataError(f"{requested_symbol}: provider returned mismatched symbol")

    bid = _positive_number(payload.get("bid"), "bid", symbol)
    ask = _positive_number(payload.get("ask"), "ask", symbol)
    mid = _positive_number(payload.get("mid"), "mid", symbol)
    spread = float(payload.get("spread", ask - bid))

    if not math.isfinite(spread) or spread < 0 or bid > ask:
        raise BiQuoteDataError(f"{symbol}: invalid bid/ask spread")
    if not bid <= mid <= ask:
        raise BiQuoteDataError(f"{symbol}: midpoint outside bid/ask range")

    timestamp_raw = payload.get("timestamp")
    try:
        timestamp = datetime.fromisoformat(str(timestamp_raw).replace("Z", "+00:00"))
        if timestamp.tzinfo is None:
            raise ValueError("timestamp must include a timezone")
        timestamp = timestamp.astimezone(timezone.utc)
    except (TypeError, ValueError) as exc:
        raise BiQuoteDataError(f"{symbol}: invalid UTC timestamp") from exc

    try:
        age = float(payload.get("quoteAgeSeconds"))
    except (TypeError, ValueError) as exc:
        raise BiQuoteDataError(f"{symbol}: invalid quote age") from exc
    if not math.isfinite(age) or age < 0:
        raise BiQuoteDataError(f"{symbol}: invalid quote age")

    market_state = str(payload.get("marketState", "unknown")).lower()
    stale = bool(payload.get("stale", False))
    if market_state == "closed":
        freshness = "Market closed — last quote"
    elif stale or age > 300:
        freshness = "Stale"
    elif age > 60:
        freshness = "Delayed"
    else:
        freshness = "Fresh"

    return {
        "symbol": symbol,
        "bid": bid,
        "ask": ask,
        "mid": mid,
        "spread": spread,
        "quote_timestamp_utc": timestamp.isoformat(),
        "quote_age_seconds": round(age, 1),
        "market_state": market_state,
        "freshness": freshness,
        "provider_source": str(payload.get("source", "BiQuote")),
    }


def fetch_live_observations(
    symbols: Iterable[str] = DEFAULT_SYMBOLS,
    timeout: float = 8.0,
    http: Any = requests,
) -> list[dict[str, Any]]:
    """Fetch a small allowlisted watchlist; failed symbols are reported, never guessed."""
    rows: list[dict[str, Any]] = []
    for raw_symbol in symbols:
        symbol = str(raw_symbol).upper().strip()
        if symbol not in DEFAULT_SYMBOLS:
            raise BiQuoteDataError(f"Unsupported observation symbol: {symbol}")
        try:
            response = http.get(
                f"{BASE_URL}/api/{symbol}",
                params={"allowStale": "true"},
                timeout=timeout,
            )
            response.raise_for_status()
            rows.append(normalize_quote(response.json(), symbol))
        except BiQuoteDataError as exc:
            rows.append({"symbol": symbol, "freshness": "Unavailable", "error": str(exc)})
        except (requests.RequestException, ValueError, TypeError) as exc:
            rows.append({
                "symbol": symbol,
                "freshness": "Unavailable",
                "error": f"{symbol}: provider request failed ({type(exc).__name__})",
            })
    return rows
