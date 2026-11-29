from __future__ import annotations

from datetime import datetime, timezone

import pandas as pd


def audit_history_quality(history: pd.DataFrame) -> dict:
    """Summarise structural quality of a daily reference-rate series."""
    required = {"date", "reference_rate"}
    if not required.issubset(history.columns):
        raise ValueError("History must contain date and reference_rate columns.")

    if history.empty:
        return {
            "status": "Unavailable", "observations": 0, "first_date": None,
            "last_date": None, "duplicate_dates": 0, "invalid_values": 0,
            "future_dates": 0, "largest_calendar_gap_days": None,
            "issues": ["No observations were supplied."],
        }

    dates = pd.to_datetime(history["date"], errors="coerce")
    rates = pd.to_numeric(history["reference_rate"], errors="coerce")
    duplicate_dates = int(dates.duplicated(keep=False).sum())
    invalid_values = int((dates.isna() | rates.isna() | (rates <= 0)).sum())
    today = datetime.now(timezone.utc).date()
    future_dates = int((dates.dt.date > today).sum()) if dates.notna().any() else 0

    valid_dates = dates.dropna().sort_values()
    largest_gap = int(valid_dates.diff().dt.days.max()) if len(valid_dates) > 1 else None

    issues = []
    if duplicate_dates:
        issues.append(f"{duplicate_dates} rows belong to duplicated dates.")
    if invalid_values:
        issues.append(f"{invalid_values} rows contain invalid dates or non-positive/missing rates.")
    if future_dates:
        issues.append(f"{future_dates} observations have future dates.")
    if largest_gap is not None and largest_gap > 7:
        issues.append(
            f"The largest gap between observations is {largest_gap} calendar days; "
            "check holidays, provider delays or missing data."
        )

    return {
        "status": "Review required" if issues else "Structural checks passed",
        "observations": int(len(history)),
        "first_date": valid_dates.min().date() if len(valid_dates) else None,
        "last_date": valid_dates.max().date() if len(valid_dates) else None,
        "duplicate_dates": duplicate_dates,
        "invalid_values": invalid_values,
        "future_dates": future_dates,
        "largest_calendar_gap_days": largest_gap,
        "issues": issues or ["No structural issues detected in the supplied series."],
    }
