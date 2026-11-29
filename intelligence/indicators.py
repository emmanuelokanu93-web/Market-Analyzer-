from __future__ import annotations

import pandas as pd


def add_context_indicators(history: pd.DataFrame) -> pd.DataFrame:
    """Add descriptive statistics; this function deliberately emits no trade signals."""
    if not {"date", "reference_rate"}.issubset(history.columns):
        raise ValueError("History must contain date and reference_rate columns.")

    result = history.sort_values("date").copy()
    rate = pd.to_numeric(result["reference_rate"], errors="coerce")
    if rate.isna().any() or (rate <= 0).any():
        raise ValueError("Reference rates must be valid positive numbers.")

    daily_return = rate.pct_change()
    result["daily_change_pct"] = daily_return * 100
    result["sma_20"] = rate.rolling(20, min_periods=20).mean()
    result["sma_50"] = rate.rolling(50, min_periods=50).mean()

    change = rate.diff()
    gains = change.clip(lower=0)
    losses = -change.clip(upper=0)
    average_gain = gains.rolling(14, min_periods=14).mean()
    average_loss = losses.rolling(14, min_periods=14).mean()
    relative_strength = average_gain / average_loss.where(average_loss != 0)
    result["rsi_14"] = 100 - (100 / (1 + relative_strength))
    result.loc[(average_loss == 0) & (average_gain > 0), "rsi_14"] = 100
    result.loc[(average_loss == 0) & (average_gain == 0), "rsi_14"] = 50

    result["volatility_20d_annualized_pct"] = daily_return.rolling(20, min_periods=20).std() * (252 ** 0.5) * 100
    result["change_20d_pct"] = (rate / rate.shift(20) - 1) * 100
    result["reference_rate"] = rate
    return result


def describe_context(indicators: pd.DataFrame) -> list[str]:
    """Return plain-language observations without directional recommendations."""
    if indicators.empty:
        return ["No historical observations are available."]

    latest = indicators.iloc[-1]
    notes = []

    sma20 = latest.get("sma_20")
    sma50 = latest.get("sma_50")
    if pd.notna(sma20) and pd.notna(sma50):
        if latest["reference_rate"] > sma20 and latest["reference_rate"] > sma50:
            notes.append("The latest reference rate is above both the 20- and 50-observation averages.")
        elif latest["reference_rate"] < sma20 and latest["reference_rate"] < sma50:
            notes.append("The latest reference rate is below both the 20- and 50-observation averages.")
        else:
            notes.append("The latest reference rate is between or near the two moving averages.")
    else:
        notes.append("More observations are needed before both moving averages can be calculated.")

    rsi = latest.get("rsi_14")
    if pd.notna(rsi):
        notes.append(f"The 14-observation RSI is {rsi:.1f}; this describes recent momentum, not a forecast.")
    else:
        notes.append("More observations are needed to calculate the 14-observation RSI.")

    volatility = latest.get("volatility_20d_annualized_pct")
    if pd.notna(volatility):
        notes.append(f"Recent 20-observation annualised historical volatility is {volatility:.2f}%.")
    else:
        notes.append("More observations are needed to estimate recent historical volatility.")

    change20 = latest.get("change_20d_pct")
    if pd.notna(change20):
        notes.append(f"The reference rate changed {change20:+.2f}% over the last 20 observations.")

    return notes
