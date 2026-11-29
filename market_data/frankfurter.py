from __future__ import annotations

from datetime import date, datetime, timezone

import pandas as pd
import requests

BASE_URL = "https://api.frankfurter.dev/v2/rates"
BASE_CURRENCY = "EUR"
CURRENCIES = ("USD", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD")
SOURCE_NAME = "European Central Bank via Frankfurter"


class ReferenceRateError(Exception):
    """Safe, user-displayable provider or data-validation error."""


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
    if frame.duplicated(["date", "quote"]).any():
        raise ReferenceRateError("The provider returned duplicate currency/date rates.")
    if any(item > datetime.now(timezone.utc).date() for item in frame["date"]):
        raise ReferenceRateError("The provider returned a future reference date.")

    latest_date = frame["date"].max()
    latest = frame[frame["date"] == latest_date].copy()
    available = set(latest["quote"])
    missing = set(CURRENCIES) - available
    if missing:
        raise ReferenceRateError(
            "The reference source did not return all requested currencies: "
            + ", ".join(sorted(missing))
        )

    return latest[["date", "base", "quote", "rate"]].sort_values("quote").reset_index(drop=True)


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


def fetch_reference_history(start_date: date, end_date: date) -> pd.DataFrame:
    """Fetch daily ECB reference observations for the supported currency basket."""
    if start_date > end_date:
        raise ReferenceRateError("The history start date must be before the end date.")
    if end_date > datetime.now(timezone.utc).date():
        raise ReferenceRateError("The history end date cannot be in the future.")

    params = {
        "base": BASE_CURRENCY,
        "quotes": ",".join(CURRENCIES),
        "from": start_date.isoformat(),
        "to": end_date.isoformat(),
        "providers": "ecb",
    }
    try:
        response = requests.get(BASE_URL, params=params, timeout=30)
        response.raise_for_status()
        payload = response.json()
    except requests.Timeout as exc:
        raise ReferenceRateError("The historical-data request timed out.") from exc
    except requests.HTTPError as exc:
        raise ReferenceRateError(f"Historical-data HTTP error ({exc.response.status_code}).") from exc
    except requests.RequestException as exc:
        raise ReferenceRateError("Could not reach the historical-data source.") from exc
    except ValueError as exc:
        raise ReferenceRateError("The historical-data source returned unreadable data.") from exc

    if not isinstance(payload, list) or not payload:
        raise ReferenceRateError("No historical reference data was returned.")

    frame = pd.DataFrame(payload)
    required = {"date", "base", "quote", "rate"}
    if not required.issubset(frame.columns):
        raise ReferenceRateError("Historical data is missing required fields.")
    try:
        frame["date"] = pd.to_datetime(frame["date"], errors="raise").dt.date
        frame["rate"] = pd.to_numeric(frame["rate"], errors="raise")
    except (TypeError, ValueError, OverflowError) as exc:
        raise ReferenceRateError("Historical data contains invalid values.") from exc

    if frame["rate"].isna().any() or (frame["rate"] <= 0).any():
        raise ReferenceRateError("Historical data contains non-positive or missing rates.")
    if set(frame["base"]) != {BASE_CURRENCY}:
        raise ReferenceRateError("Historical data contains an unexpected base currency.")
    if frame.duplicated(["date", "quote"]).any():
        raise ReferenceRateError("Historical data contains duplicate observations.")
    if any(item < start_date or item > end_date for item in frame["date"]):
        raise ReferenceRateError("Historical data contains observations outside the requested range.")

    return frame[["date", "base", "quote", "rate"]].sort_values(["date", "quote"]).reset_index(drop=True)


def build_cross_rates(reference_rates: pd.DataFrame, pairs: tuple[str, ...]) -> pd.DataFrame:
    """Derive cross rates from EUR reference rates; these are not live quotes."""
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


def build_pair_history(history: pd.DataFrame, pair: str) -> pd.DataFrame:
    """Derive a daily pair series; missing dates are not forward-filled."""
    try:
        base, quote = pair.split("/")
    except ValueError as exc:
        raise ReferenceRateError("Invalid currency pair.") from exc

    if base not in (BASE_CURRENCY, *CURRENCIES) or quote not in (BASE_CURRENCY, *CURRENCIES):
        raise ReferenceRateError(f"Unsupported currency pair: {pair}")

    rows = []
    for observation_date, group in history.groupby("date"):
        rates = {BASE_CURRENCY: 1.0}
        rates.update({row.quote: float(row.rate) for row in group.itertuples(index=False)})
        if base in rates and quote in rates:
            rows.append({
                "date": observation_date,
                "pair": pair,
                "reference_rate": rates[quote] / rates[base],
            })

    if not rows:
        raise ReferenceRateError(f"No historical observations are available for {pair}.")

    result = pd.DataFrame(rows).sort_values("date").reset_index(drop=True)
    if result["reference_rate"].isna().any() or (result["reference_rate"] <= 0).any():
        raise ReferenceRateError("Derived history contains invalid rates.")
    return result


def freshness_label(rate_date: date) -> tuple[str, str]:
    age_days = (datetime.now(timezone.utc).date() - rate_date).days
    if age_days < 0:
        return "Invalid date", "The provider date is in the future."
    if age_days <= 4:
        return "Recent reference rate", f"Published {age_days} day(s) ago."
    if age_days <= 7:
        return "Older than expected", f"Published {age_days} days ago; check for holidays or delays."
    return "Stale", f"Published {age_days} days ago. Do not treat this as current."
