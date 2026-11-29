from __future__ import annotations

import pandas as pd


def evaluate_persistence_baseline(history: pd.DataFrame) -> dict:
    """Evaluate a simple direction-persistence benchmark, without simulating trades or capital."""
    if "reference_rate" not in history.columns:
        raise ValueError("History must contain reference_rate.")

    rates = pd.to_numeric(history["reference_rate"], errors="coerce")
    if rates.isna().any() or (rates <= 0).any():
        raise ValueError("Reference rates must be positive valid numbers.")

    actual = rates.pct_change().apply(lambda value: 1 if value > 0 else (-1 if value < 0 else 0))
    predicted = actual.shift(1)
    valid = predicted.notna() & (predicted != 0) & (actual != 0)
    count = int(valid.sum())

    if count == 0:
        return {
            "observations": 0,
            "directional_accuracy_pct": None,
            "description": "Not enough non-flat consecutive observations to evaluate the baseline.",
        }

    accuracy = float((predicted[valid] == actual[valid]).mean() * 100)
    return {
        "observations": count,
        "directional_accuracy_pct": accuracy,
        "description": (
            "Historical one-step direction-persistence benchmark only. "
            "It excludes trading costs, execution, position sizing and capital returns; "
            "it is not a trading strategy or forecast."
        ),
    }
