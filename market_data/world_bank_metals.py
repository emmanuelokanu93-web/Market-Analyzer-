from __future__ import annotations

from datetime import date
from html.parser import HTMLParser
from io import BytesIO
import re
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests

LANDING_PAGE = "https://www.worldbank.org/en/research/commodity-markets"
WORKBOOK_NAME = "CMO-Historical-Data-Monthly.xlsx"
SOURCE_NAME = "World Bank Commodity Price Data (Pink Sheet)"
TIMEOUT_SECONDS = 90


class MetalsDataError(Exception):
    """Provider, workbook, or validation error for historical metals data."""


class _WorkbookLinkParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links: list[str] = []

    def handle_starttag(self, tag, attrs):
        if tag.lower() != "a":
            return
        for key, value in attrs:
            if key.lower() == "href" and value and WORKBOOK_NAME in value:
                self.links.append(value)


def discover_monthly_workbook_url(page_html: str) -> str:
    """Find the current monthly workbook link on the official World Bank page."""
    parser = _WorkbookLinkParser()
    parser.feed(page_html)
    for href in parser.links:
        candidate = urljoin(LANDING_PAGE, href)
        parsed = urlparse(candidate)
        if parsed.scheme == "https" and parsed.hostname == "thedocs.worldbank.org":
            return candidate
    raise MetalsDataError("The current World Bank monthly workbook link was not found.")


def _parse_month(value: object):
    if isinstance(value, (pd.Timestamp, date)):
        return pd.Timestamp(value).to_period("M").to_timestamp()
    match = re.fullmatch(r"\s*(\d{4})\s*M\s*(\d{1,2})\s*", str(value), re.IGNORECASE)
    if not match:
        return None
    year, month = int(match.group(1)), int(match.group(2))
    if month < 1 or month > 12:
        return None
    return pd.Timestamp(year=year, month=month, day=1)


def parse_monthly_metals_workbook(workbook_bytes: bytes) -> pd.DataFrame:
    """Parse the World Bank Monthly Prices worksheet without assuming fixed row offsets."""
    if not workbook_bytes:
        raise MetalsDataError("The World Bank workbook download was empty.")
    try:
        sheet = pd.read_excel(BytesIO(workbook_bytes), sheet_name="Monthly Prices", header=None)
    except Exception as exc:
        raise MetalsDataError("The World Bank monthly workbook could not be read.") from exc
    if sheet.empty:
        raise MetalsDataError("The World Bank monthly prices worksheet is empty.")

    header_index = None
    gold_index = silver_index = None
    for row_index in range(min(len(sheet), 15)):
        labels = [str(value).strip().casefold() for value in sheet.iloc[row_index].tolist()]
        gold_candidates = [i for i, label in enumerate(labels) if label in {"gold", "gold (us$/troy oz)", "gold (us$ per troy oz)"}]
        silver_candidates = [i for i, label in enumerate(labels) if label in {"silver", "silver (us$/troy oz)", "silver (us$ per troy oz)"}]
        if gold_candidates and silver_candidates:
            header_index, gold_index, silver_index = row_index, gold_candidates[0], silver_candidates[0]
            break
    if header_index is None:
        raise MetalsDataError("Gold and silver columns were not found in the World Bank workbook.")

    unit_row = sheet.iloc[header_index + 1] if header_index + 1 < len(sheet) else pd.Series(dtype=object)
    units = {}
    for label, column_index in (("Gold", gold_index), ("Silver", silver_index)):
        unit = unit_row.iloc[column_index] if column_index < len(unit_row) else None
        units[label] = str(unit).strip() if pd.notna(unit) and str(unit).strip() else "USD per troy ounce"

    rows = []
    for row_index in range(header_index + 1, len(sheet)):
        row = sheet.iloc[row_index]
        period = _parse_month(row.iloc[0] if len(row) else None)
        if period is None:
            continue
        for label, column_index, symbol in (
            ("Gold", gold_index, "XAU"),
            ("Silver", silver_index, "XAG"),
        ):
            raw_value = row.iloc[column_index] if column_index < len(row) else None
            value = pd.to_numeric(raw_value, errors="coerce")
            if pd.notna(value) and float(value) > 0:
                rows.append({
                    "date": period,
                    "instrument": symbol,
                    "metal": label,
                    "price_usd": float(value),
                    "unit": units[label],
                    "source": SOURCE_NAME,
                })

    if not rows:
        raise MetalsDataError("No valid gold or silver observations were found.")
    result = pd.DataFrame(rows).sort_values(["instrument", "date"]).reset_index(drop=True)
    if result.duplicated(["date", "instrument"]).any():
        raise MetalsDataError("The World Bank workbook contains duplicate metal observations.")
    if (result["price_usd"] <= 0).any():
        raise MetalsDataError("The World Bank workbook contains non-positive prices.")
    return result


def fetch_monthly_metals_history() -> pd.DataFrame:
    """Discover and retrieve the latest official World Bank monthly workbook."""
    headers = {"User-Agent": "MarketAnalyzer/1.0 (educational historical data)"}
    try:
        landing = requests.get(LANDING_PAGE, headers=headers, timeout=30)
        landing.raise_for_status()
        workbook_url = discover_monthly_workbook_url(landing.text)
        workbook = requests.get(workbook_url, headers=headers, timeout=TIMEOUT_SECONDS)
        workbook.raise_for_status()
    except MetalsDataError:
        raise
    except requests.RequestException as exc:
        raise MetalsDataError("Could not retrieve the World Bank commodity data.") from exc
    return parse_monthly_metals_workbook(workbook.content)
