from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd
import requests

BASE_URL = "https://api.frankfurter.dev/v2/rates"
BASE_CURRENCY = "EUR"
CURRENCIES = ("USD", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD")
SOURCE_NAME = "European Central Bank via Frankfurter"


class ReferenceRateError(Exception):
    """Safe, user-displayable reference-data error."""


def parse_reference_rates(payload: object) -> pd.DataFrame:
    if not isinstance(payload, list) or not payload:
        raise ReferenceRateError("No reference rates were returned.")

    frame = pd.DataFrame(payload)
    required = {"date", "base", "quote", "rate"}
    if not required.issubset(frame.columns):
        raise ReferenceRateError("The reference-data response is missing required fields.")

    try:
        frame["date"] = pd.to_datetime(frame["date"], errors="raise").dt.date
        frame["rate"] = pd.to_numeric(frame["rate"], errors="raise")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ReferenceRateError("The reference-data response contains invalid values.") from exc

    if frame["rate"].isna().any() or (frame["rate"] <= 0).any():
        raise ReferenceRateError("The provider returned an invalid exchange rate.")
    if set(frame["base"]) != {BASE_CURRENCY}:
        raise ReferenceRateError("Unexpected base currency in provider response.")
    if frame["quote"].duplicated().any():
        raise ReferenceRateError("The provider returned duplicate currency rates.")

    latest_date = frame["date"].max()
    frame = frame[frame["date"] == latest_date].copy()
    available = set(frame["quote"])
    missing = set(CURRENCIES) - available
    if missing:
        raise ReferenceRateError(
            "The reference source did not return all requested currencies: "
            + ", ".join(sorted(missing))
        )

    return frame[["date", "base", "quote", "rate"]].sort_values("quote").reset_index(drop=True)


def fetch_reference_rates() -> pd.DataFrame:
    """Fetch the latest ECB reference rates through the free Frankfurter API."""
    params = {
        "base": BASE_CURRENCY,
        "quotes": ",".join(CURRENCIES),
        "providers": "ecb",
    }
    try:
        response = requests.get(BASE_URL, params=params, timeout=20)
        response.raise_for_status()
        payload = response.json()
    except requests.Timeout as exc:
        raise ReferenceRateError("The reference-rate request timed out. Try again later.") from exc
    except requests.HTTPError as exc:
        raise ReferenceRateError(f"Reference-data HTTP error ({exc.response.status_code}).") from exc
    except requests.RequestException as exc:
        raise ReferenceRateError("Could not reach the reference-rate source.") from exc
    except ValueError as exc:
        raise ReferenceRateError("The reference-rate source returned unreadable data.") from exc

    return parse_reference_rates(payload)


def build_cross_rates(reference_rates: pd.DataFrame, pairs: tuple[str, ...]) -> pd.DataFrame:
    """Derive currency crosses from rates quoted against EUR; these are not live quotes."""
    eur_rates = {BASE_CURRENCY: 1.0}
    for row in reference_rates.itertuples(index=False):
        eur_rates[row.quote] = float(row.rate)

    rows = []
    rate_date = reference_rates["date"].max()
    for pair in pairs:
        try:
            base, quote = pair.split("/")
            base_value = eur_rates[base]
            quote_value = eur_rates[quote]
        except (ValueError, KeyError) as exc:
            raise ReferenceRateError(f"Reference rates are unavailable for {pair}.") from exc

        rows.append({
            "pair": pair,
            "reference_rate": quote_value / base_value,
            "date": rate_date,
            "source": SOURCE_NAME,
        })

    return pd.DataFrame(rows)


def freshness_label(rate_date: date) -> tuple[str, str]:
    age_days = (datetime.now(timezone.utc).date() - rate_date).days
    if age_days < 0:
        return "Invalid date", "The provider date is in the future."
    if age_days <= 4:
        return "Recent reference rate", f"Published {age_days} day(s) ago."
    if age_days <= 7:
        return "Older than expected", f"Published {age_days} days ago; check for holidays or delays."
    return "Stale", f"Published {age_days} days ago. Do not treat this as current."
