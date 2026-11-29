from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd
import requests

API_BASE = "https://api.worldbank.org/v2"
SOURCE_NAME = "World Bank World Development Indicators"
DEFAULT_COUNTRIES = ("USA", "WLD", "NGA")
DEFAULT_INDICATORS = {
    "FP.CPI.TOTL.ZG": "Consumer price inflation (annual %)",
    "NY.GDP.MKTP.KD.ZG": "GDP growth (annual %)",
    "NY.GDP.MKTP.CD": "GDP (current US$)",
}


class MacroDataError(Exception):
    """Provider, schema, or validation error for World Bank macro data."""


def parse_indicator_response(payload: object, indicator_code: str) -> pd.DataFrame:
    if not isinstance(payload, list) or len(payload) < 2 or not isinstance(payload[1], list):
        raise MacroDataError("The World Bank API returned an unexpected response.")
    rows = []
    for item in payload[1]:
        if not isinstance(item, dict):
            continue
        try:
            year = int(item["date"])
            value = pd.to_numeric(item.get("value"), errors="coerce")
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
        if pd.isna(value):
            continue
        country_code = item.get("countryiso3code")
        country = item.get("country") or {}
        country_name = country.get("value") if isinstance(country, dict) else str(country)
        if not country_code:
            continue
        rows.append({
            "year": year,
            "country_code": str(country_code),
            "country": country_name or str(country_code),
            "indicator_code": indicator_code,
            "indicator": DEFAULT_INDICATORS.get(indicator_code, indicator_code),
            "value": float(value),
            "source": SOURCE_NAME,
        })
    if not rows:
        raise MacroDataError(f"No observations were returned for indicator {indicator_code}.")
    result = pd.DataFrame(rows).sort_values(["country_code", "year"]).reset_index(drop=True)
    if result.duplicated(["country_code", "year", "indicator_code"]).any():
        raise MacroDataError(f"Duplicate observations were returned for {indicator_code}.")
    return result


def fetch_macro_history(
    countries: tuple[str, ...] = DEFAULT_COUNTRIES,
    start_year: int = 2000,
    end_year: int | None = None,
    indicators: dict[str, str] | None = None,
) -> pd.DataFrame:
    """Fetch annual World Bank indicators; missing country-years remain missing."""
    if not countries or any(not isinstance(code, str) or len(code) != 3 for code in countries):
        raise MacroDataError("Provide one or more three-letter country or aggregate codes.")
    current_year = datetime.now(timezone.utc).year
    end_year = current_year - 1 if end_year is None else end_year
    if start_year < 1960 or end_year < start_year or end_year >= current_year + 1:
        raise MacroDataError("The requested macroeconomic year range is invalid.")

    selected = indicators or DEFAULT_INDICATORS
    if not selected:
        raise MacroDataError("At least one World Bank indicator is required.")
    country_path = ";".join(countries)
    frames = []
    for indicator_code in selected:
        url = f"{API_BASE}/country/{country_path}/indicator/{indicator_code}"
        params = {
            "format": "json",
            "date": f"{start_year}:{end_year}",
            "per_page": 500,
        }
        try:
            response = requests.get(url, params=params, timeout=30)
            response.raise_for_status()
            payload = response.json()
        except requests.Timeout as exc:
            raise MacroDataError("The World Bank macro-data request timed out.") from exc
        except requests.HTTPError as exc:
            raise MacroDataError(f"World Bank API HTTP error ({exc.response.status_code}).") from exc
        except requests.RequestException as exc:
            raise MacroDataError("Could not reach the World Bank macro-data API.") from exc
        except ValueError as exc:
            raise MacroDataError("The World Bank API returned unreadable JSON.") from exc
        frames.append(parse_indicator_response(payload, indicator_code))

    result = pd.concat(frames, ignore_index=True)
    result = result[
        result["country_code"].isin(countries)
        & result["year"].between(start_year, end_year)
    ].copy()
    if result.empty:
        raise MacroDataError("No macroeconomic observations matched the requested coverage.")
    if result.duplicated(["country_code", "year", "indicator_code"]).any():
        raise MacroDataError("The combined macroeconomic dataset contains duplicate observations.")
    return result.sort_values(["indicator_code", "country_code", "year"]).reset_index(drop=True)
