from __future__ import annotations

from dataclasses import dataclass, replace

from .engine import PaperDecision, PaperQuote, evaluate_for_paper
from .signals import ParsedSignal


@dataclass(frozen=True)
class ComparedPaperPaths:
    provider_path: PaperDecision
    independent_path: PaperDecision
    directions_agree: bool
    comparison_only: bool = True


def compare_paper_paths(
    provider_signal: ParsedSignal,
    independent_side: str,
    quote: PaperQuote,
    *,
    max_quote_age_seconds: float = 30.0,
    max_spread: float = 0.0005,
    hypothetical_units: float = 1000.0,
) -> ComparedPaperPaths:
    """Compare two paper outcomes on the same synthetic quote.

    independent_side is an experimental direction supplied by a separately
    configured research rule or manual reviewer. This module does not claim
    to generate an accurate market prediction.
    """
    side = independent_side.upper()
    if side not in {"BUY", "SELL"}:
        raise ValueError("Independent comparison direction must be BUY or SELL.")
    if provider_signal.side == side:
        independent_signal = provider_signal
    else:
        # Reverse the supplied protective levels for a controlled opposite-side
        # comparison; this is a test convention, not a generated trade plan.
        independent_signal = replace(
            provider_signal,
            side=side,
            stop_loss=provider_signal.take_profit,
            take_profit=provider_signal.stop_loss,
        )
    common = {
        "max_quote_age_seconds": max_quote_age_seconds,
        "max_spread": max_spread,
        "hypothetical_units": hypothetical_units,
    }
    return ComparedPaperPaths(
        provider_path=evaluate_for_paper(provider_signal, quote, **common),
        independent_path=evaluate_for_paper(independent_signal, quote, **common),
        directions_agree=(provider_signal.side == side),
    )
