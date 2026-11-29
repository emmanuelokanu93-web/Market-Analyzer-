from __future__ import annotations
import json
import re
from dataclasses import dataclass
from typing import Any

class SignalParseError(ValueError):
    pass

@dataclass(frozen=True)
class ParsedSignal:
    symbol: str
    side: str
    entry: float | None
    stop_loss: float | None
    take_profit: float | None
    provider_probability: float | None
    raw_text: str
    format_type: str

def _number(value: Any, field: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        result = float(str(value).replace(",", ""))
    except (TypeError, ValueError) as exc:
        raise SignalParseError(f"{field} must be numeric.") from exc
    if result <= 0:
        raise SignalParseError(f"{field} must be greater than zero.")
    return result

def _normalise(payload: dict[str, Any], raw_text: str, format_type: str) -> ParsedSignal:
    symbol = str(payload.get("symbol", payload.get("pair", ""))).upper().replace("/", "").replace("-", "")
    side = str(payload.get("side", payload.get("direction", ""))).upper()
    if not re.fullmatch(r"[A-Z0-9]{3,12}", symbol):
        raise SignalParseError("A valid symbol/pair is required.")
    if side not in {"BUY", "SELL"}:
        raise SignalParseError("Direction must be BUY or SELL.")
    probability = payload.get("probability", payload.get("confidence"))
    probability_value = None
    if probability is not None and probability != "":
        probability_value = _number(probability, "probability")
        if probability_value is None:
            raise SignalParseError("Probability is missing.")
        if probability_value > 1:
            if probability_value <= 100:
                probability_value /= 100
            else:
                raise SignalParseError("Probability must be between 0 and 1, or 0 and 100%.")
    return ParsedSignal(
        symbol=symbol, side=side,
        entry=_number(payload.get("entry"), "entry"),
        stop_loss=_number(payload.get("stop_loss", payload.get("sl")), "stop_loss"),
        take_profit=_number(payload.get("take_profit", payload.get("tp")), "take_profit"),
        provider_probability=probability_value, raw_text=raw_text, format_type=format_type,
    )

def parse_signal(raw_text: str) -> ParsedSignal:
    """Parse JSON or common free-text notation; never sends an order."""
    if not isinstance(raw_text, str) or not raw_text.strip():
        raise SignalParseError("Signal text is empty.")
    text = raw_text.strip()
    if text.startswith("{"):
        try:
            payload = json.loads(text)
        except json.JSONDecodeError as exc:
            raise SignalParseError("Structured signal is not valid JSON.") from exc
        if not isinstance(payload, dict):
            raise SignalParseError("Structured signal must be a JSON object.")
        return _normalise(payload, text, "structured")
    upper = text.upper()
    side_match = re.search(r"\b(BUY|SELL)\b", upper)
    if not side_match:
        raise SignalParseError("Could not find BUY or SELL direction.")
    symbol_match = re.search(r"\b(?!BUY\b|SELL\b)([A-Z]{3})\s*[/_-]\s*([A-Z]{3})\b", upper)
    if not symbol_match:
        raise SignalParseError("Could not identify a six-letter currency pair.")
    def find_value(labels: str) -> float | None:
        match = re.search(rf"(?:{labels})\s*[:=@-]?\s*([0-9]+(?:\.[0-9]+)?)", upper)
        return _number(match.group(1), labels) if match else None
    probability = find_value(r"PROBABILITY|CONFIDENCE|PROB")
    if probability is not None and 1 < probability <= 100:
        probability /= 100
    payload = {
        "symbol": symbol_match.group(1) + symbol_match.group(2),
        "side": side_match.group(1), "entry": find_value(r"ENTRY|PRICE"),
        "stop_loss": find_value(r"STOP\s*LOSS|STOPLOSS|SL"),
        "take_profit": find_value(r"TAKE\s*PROFIT|TAKEPROFIT|TP"),
        "probability": probability,
    }
    return _normalise(payload, text, "free_text")
