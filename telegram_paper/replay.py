"""Timestamp-safe historical replay for educational paper research only.

Bars are timestamped at their OPEN. A signal may only enter at the OPEN of the
first bar strictly after its timestamp. That entry bar is not inspected for
exits; outcome checks begin with the following bar to avoid using price
movement that may have occurred before the signal was available.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from math import isfinite
from statistics import mean
from typing import Any, Iterable

from .signals import ParsedSignal


class ReplayDataError(ValueError):
    """Raised when historical inputs cannot be replayed safely."""


@dataclass(frozen=True)
class HistoricalBar:
    timestamp: datetime  # UTC bar-open timestamp
    open: float
    high: float
    low: float
    close: float


@dataclass(frozen=True)
class ReplayOutcome:
    symbol: str
    side: str
    signal_at: str
    entry_at: str | None
    exit_at: str | None
    status: str
    entry_price: float | None
    exit_price: float | None
    gross_return_pct: float | None
    assumed_cost_pct: float
    net_return_pct: float | None
    bars_observed: int
    note: str
    paper_only: bool = True


def _utc(value: datetime | str, field: str) -> datetime:
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ReplayDataError(f"{field} must be an ISO-8601 timestamp.") from exc
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ReplayDataError(f"{field} must include an explicit timezone.")
    return value.astimezone(timezone.utc)


def _bar(value: HistoricalBar | dict[str, Any]) -> HistoricalBar:
    if isinstance(value, HistoricalBar):
        item = value
    else:
        try:
            item = HistoricalBar(
                timestamp=_utc(value["timestamp"], "Bar timestamp"),
                open=float(value["open"]), high=float(value["high"]),
                low=float(value["low"]), close=float(value["close"]),
            )
        except (KeyError, TypeError, ValueError) as exc:
            raise ReplayDataError(f"Invalid historical bar: {exc}") from exc
    stamp = _utc(item.timestamp, "Bar timestamp")
    prices = (item.open, item.high, item.low, item.close)
    if not all(isfinite(float(price)) and float(price) > 0 for price in prices):
        raise ReplayDataError("Bar prices must be finite positive numbers.")
    if item.high < max(item.open, item.close, item.low) or item.low > min(item.open, item.close, item.high):
        raise ReplayDataError("Bar OHLC values are internally inconsistent.")
    return HistoricalBar(stamp, *map(float, prices))


def replay_signal(
    signal: ParsedSignal,
    signal_at: datetime | str,
    bars: Iterable[HistoricalBar | dict[str, Any]],
    *,
    max_bars: int = 100,
    assumed_cost_bps: float = 0.0,
) -> ReplayOutcome:
    """Replay one parsed signal using OHLC bars; never predicts or places orders."""
    signal_time = _utc(signal_at, "Signal timestamp")
    if max_bars < 1:
        raise ReplayDataError("max_bars must be at least one.")
    if not isfinite(assumed_cost_bps) or assumed_cost_bps < 0 or assumed_cost_bps > 500:
        raise ReplayDataError("Assumed cost must be between 0 and 500 basis points.")
    if signal.entry is None or signal.stop_loss is None or signal.take_profit is None:
        return ReplayOutcome(signal.symbol, signal.side, signal_time.isoformat(), None, None,
            "INCOMPLETE_SIGNAL", None, None, None, assumed_cost_bps / 100,
            None, 0, "Entry, stop-loss and take-profit are all required for this study.")
    raw = list(bars)
    parsed_bars = [_bar(bar) for bar in raw]
    raw_stamps = [bar.timestamp for bar in parsed_bars]
    if raw_stamps != sorted(raw_stamps):
        raise ReplayDataError("Bars must be supplied in chronological order.")
    if len(raw_stamps) != len(set(raw_stamps)):
        raise ReplayDataError("Duplicate bar timestamps are not allowed.")
    ordered = parsed_bars
    future = [bar for bar in ordered if bar.timestamp > signal_time]
    if not future:
        return ReplayOutcome(signal.symbol, signal.side, signal_time.isoformat(), None, None,
            "MISSING_FUTURE_DATA", None, None, None, assumed_cost_bps / 100,
            None, 0, "No bar opens strictly after the signal timestamp.")
    entry_bar = future[0]
    # Entry at next bar open; do not inspect that bar's high/low for exits.
    entry = entry_bar.open
    subsequent = [bar for bar in future[1:max_bars + 1]]
    if not subsequent:
        return ReplayOutcome(signal.symbol, signal.side, signal_time.isoformat(),
            entry_bar.timestamp.isoformat(), None, "INSUFFICIENT_FOLLOWUP",
            entry, None, None, assumed_cost_bps / 100, None, 0,
            "No complete post-entry bar is available; no outcome is inferred.")
    for index, bar in enumerate(subsequent, start=1):
        if signal.side == "BUY":
            stop_hit = bar.low <= signal.stop_loss
            target_hit = bar.high >= signal.take_profit
        else:
            stop_hit = bar.high >= signal.stop_loss
            target_hit = bar.low <= signal.take_profit
        if stop_hit and target_hit:
            return ReplayOutcome(signal.symbol, signal.side, signal_time.isoformat(),
                entry_bar.timestamp.isoformat(), bar.timestamp.isoformat(), "AMBIGUOUS_BAR",
                entry, None, None, assumed_cost_bps / 100, None, index,
                "Both levels occur within one OHLC bar; intrabar order is unknowable.")
        if stop_hit or target_hit:
            level = signal.stop_loss if stop_hit else signal.take_profit
            # If the bar opens beyond the level, use its open as a conservative
            # gap-through convention; otherwise use the stated level.
            if signal.side == "BUY":
                exit_price = min(bar.open, level) if stop_hit else max(bar.open, level)
                gross = (exit_price - entry) / entry * 100
            else:
                exit_price = max(bar.open, level) if stop_hit else min(bar.open, level)
                gross = (entry - exit_price) / entry * 100
            cost = assumed_cost_bps / 100
            net = gross - cost
            return ReplayOutcome(signal.symbol, signal.side, signal_time.isoformat(),
                entry_bar.timestamp.isoformat(), bar.timestamp.isoformat(),
                "STOP_REACHED" if stop_hit else "TARGET_REACHED", entry, exit_price,
                gross, cost, net, index,
                "Hypothetical OHLC-level outcome; costs are user-assumed, not observed.")
    last = subsequent[-1]
    gross = ((last.close - entry) / entry * 100 if signal.side == "BUY"
             else (entry - last.close) / entry * 100)
    cost = assumed_cost_bps / 100
    return ReplayOutcome(signal.symbol, signal.side, signal_time.isoformat(),
        entry_bar.timestamp.isoformat(), last.timestamp.isoformat(), "HORIZON_END",
        entry, last.close, gross, cost, gross - cost, len(subsequent),
        "Closed at the final available close within the configured replay horizon.")


def replay_many(
    signals: Iterable[tuple[ParsedSignal, datetime | str]],
    bars_by_symbol: dict[str, Iterable[HistoricalBar | dict[str, Any]]],
    *,
    max_bars: int = 100,
    assumed_cost_bps: float = 0.0,
) -> list[ReplayOutcome]:
    results = []
    cache = {key.upper().replace("/", ""): list(value)
             for key, value in bars_by_symbol.items()}
    for signal, timestamp in signals:
        bars = cache.get(signal.symbol)
        if bars is None:
            stamp = _utc(timestamp, "Signal timestamp")
            results.append(ReplayOutcome(signal.symbol, signal.side, stamp.isoformat(),
                None, None, "MISSING_SYMBOL_DATA", None, None, None,
                assumed_cost_bps / 100, None, 0, "No historical bars supplied for this symbol."))
            continue
        results.append(replay_signal(signal, timestamp, bars, max_bars=max_bars,
                                     assumed_cost_bps=assumed_cost_bps))
    return results


@dataclass(frozen=True)
class ReplayComparison:
    provider_path: ReplayOutcome
    independent_path: ReplayOutcome
    directions_agree: bool
    comparison_only: bool = True


def replay_comparison(
    provider_signal: ParsedSignal,
    independent_side: str,
    signal_at: datetime | str,
    bars: Iterable[HistoricalBar | dict[str, Any]],
    *,
    max_bars: int = 100,
    assumed_cost_bps: float = 0.0,
) -> ReplayComparison:
    """Replay provider and separately supplied research directions on identical data."""
    from dataclasses import replace

    side = independent_side.upper()
    if side not in {"BUY", "SELL"}:
        raise ReplayDataError("Independent direction must be BUY or SELL.")
    rows = list(bars)
    independent = provider_signal
    if side != provider_signal.side:
        independent = replace(
            provider_signal, side=side,
            stop_loss=provider_signal.take_profit,
            take_profit=provider_signal.stop_loss,
        )
    common = {"max_bars": max_bars, "assumed_cost_bps": assumed_cost_bps}
    return ReplayComparison(
        provider_path=replay_signal(provider_signal, signal_at, rows, **common),
        independent_path=replay_signal(independent, signal_at, rows, **common),
        directions_agree=(provider_signal.side == side),
    )


def summarise_outcomes(outcomes: Iterable[ReplayOutcome]) -> dict[str, Any]:
    rows = list(outcomes)
    eligible = [row for row in rows if row.net_return_pct is not None]
    wins = [row for row in eligible if row.net_return_pct > 0]
    losses = [row for row in eligible if row.net_return_pct < 0]
    neutral = len(eligible) - len(wins) - len(losses)
    values = [row.net_return_pct for row in eligible]
    return {
        "paper_only": True,
        "signals_total": len(rows),
        "measured_outcomes": len(eligible),
        "excluded_or_unresolved": len(rows) - len(eligible),
        "wins": len(wins),
        "losses": len(losses),
        "neutral": neutral,
        "positive_outcome_rate_pct": (len(wins) / len(eligible) * 100) if eligible else None,
        "mean_net_return_pct": mean(values) if values else None,
        "median_net_return_pct": (sorted(values)[len(values)//2] if len(values) % 2
            else (sum(sorted(values)[len(values)//2-1:len(values)//2+1]) / 2 if values else None)),
        "status_counts": {status: sum(row.status == status for row in rows)
                          for status in sorted({row.status for row in rows})},
        "warning": "Historical hypothetical results are not forecasts or evidence of future performance.",
    }


def outcome_to_dict(outcome: ReplayOutcome) -> dict[str, Any]:
    return asdict(outcome)
