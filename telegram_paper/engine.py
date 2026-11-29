from __future__ import annotations
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from time import monotonic_ns, time_ns
from .signals import ParsedSignal

@dataclass(frozen=True)
class PaperQuote:
    symbol: str
    bid: float
    ask: float
    observed_at: datetime
    source: str = "synthetic"
    is_synthetic: bool = True

@dataclass(frozen=True)
class PaperDecision:
    status: str
    reason: str
    simulated_entry: float | None
    simulated_units: float
    spread: float | None
    received_wall_time_ns: int
    decision_wall_time_ns: int
    decision_elapsed_ns: int
    paper_only: bool = True

def evaluate_for_paper(signal: ParsedSignal, quote: PaperQuote, *,
                       received_wall_time_ns: int | None = None,
                       max_quote_age_seconds: float = 30.0,
                       max_spread: float = 0.0005,
                       hypothetical_units: float = 1000.0) -> PaperDecision:
    """Evaluate explicitly synthetic data. There is no broker or order API."""
    if hypothetical_units <= 0:
        raise ValueError("Abstract paper units must be greater than zero.")
    if max_quote_age_seconds <= 0 or max_spread <= 0:
        raise ValueError("Paper quote age and spread thresholds must be positive.")
    start = monotonic_ns()
    received = received_wall_time_ns if received_wall_time_ns is not None else time_ns()
    now = datetime.now(timezone.utc)
    observed = quote.observed_at
    if observed.tzinfo is None:
        observed = observed.replace(tzinfo=timezone.utc)
    age = (now - observed.astimezone(timezone.utc)).total_seconds()
    spread = quote.ask - quote.bid if quote.bid > 0 and quote.ask > 0 else None
    def result(status: str, reason: str, entry: float | None = None, units: float = 0.0):
        return PaperDecision(status, reason, entry, units, spread, received, time_ns(),
                             monotonic_ns() - start)
    if not quote.is_synthetic or quote.source != "synthetic":
        return result("REJECTED", "Only explicitly synthetic quotes are accepted.")
    if quote.symbol.upper().replace("/", "") != signal.symbol:
        return result("REJECTED", "Quote symbol does not match the parsed signal.")
    if quote.bid <= 0 or quote.ask <= 0 or quote.ask < quote.bid:
        return result("REJECTED", "Quote prices are invalid.")
    if age < -2:
        return result("REJECTED", "Quote timestamp is in the future.")
    if age > max_quote_age_seconds:
        return result("EXPIRED", "Synthetic quote is stale.")
    if spread is None or spread > max_spread:
        return result("REJECTED", "Synthetic spread exceeds the paper threshold.")
    entry = quote.ask if signal.side == "BUY" else quote.bid
    if signal.entry is not None and abs(entry - signal.entry) / signal.entry > 0.002:
        return result("REJECTED", "Synthetic quote is too far from the stated entry.")
    if signal.stop_loss is not None:
        if signal.side == "BUY" and signal.stop_loss >= entry:
            return result("REJECTED", "BUY stop-loss must be below simulated entry.")
        if signal.side == "SELL" and signal.stop_loss <= entry:
            return result("REJECTED", "SELL stop-loss must be above simulated entry.")
    if signal.take_profit is not None:
        if signal.side == "BUY" and signal.take_profit <= entry:
            return result("REJECTED", "BUY take-profit must be above simulated entry.")
        if signal.side == "SELL" and signal.take_profit >= entry:
            return result("REJECTED", "SELL take-profit must be below simulated entry.")
    return result("SIMULATED", "Synthetic quote passed checks. No order was sent.",
                  entry=entry, units=float(hypothetical_units))

def decision_to_dict(decision: PaperDecision) -> dict:
    return asdict(decision)
