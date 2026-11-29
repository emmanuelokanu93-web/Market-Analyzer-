# Historical Telegram Signal Replay

This module is educational and paper-only. It has no broker adapter, live order route, capital sizing or execution capability.

## Input contract

Historical OHLC CSV columns:
- `timestamp`: timezone-aware ISO-8601 timestamp in UTC preferred; timestamp denotes the **bar open**.
- `symbol`: instrument identifier, e.g. `EURUSD`.
- `open`, `high`, `low`, `close`: finite positive OHLC values with internally consistent ranges.

Archived signals are one JSON object per line and require the original timezone-aware `timestamp`, `symbol`, `side`, `entry`, `stop_loss` and `take_profit`. The timestamp must represent when the signal was actually available, not when it was later entered into the study.

## Timing and look-ahead safeguards

1. A signal cannot use a bar that opened at or before its timestamp.
2. Entry is simulated at the open of the first bar strictly after the signal timestamp.
3. The entry bar's high and low are not inspected for exits. Exit evaluation begins with the following bar.
4. Bars must be chronologically ordered and have unique timestamps.
5. If both protective levels fall inside one OHLC bar, the outcome is marked `AMBIGUOUS_BAR` and excluded from return statistics because intrabar ordering is unknown.
6. Missing symbol data, missing follow-up bars and incomplete signals remain visible as unresolved statuses; they are not silently counted as losses or wins.
7. Gap-through exits use the bar open as a conservative price convention.
8. User-entered costs are explicit hypothetical basis-point deductions, not observed trading costs.

## Metrics

The report shows the total signal count, measured-outcome count, unresolved count, positive/negative/neutral outcomes, positive-outcome rate, mean and median net percentage change, and status counts. The positive-outcome rate denominator is only outcomes with a measurable simulated return. Every report includes a warning that historical hypothetical outcomes are not forecasts.

## Important source limitation

The existing Frankfurter/ECB adapter supplies daily reference rates. It is not a source of intraday OHLC bars, executable bid/ask quotes or tick data. It must not be silently converted into intraday execution history. Use a separately sourced historical dataset with documented provenance and licensing, or clearly labelled synthetic fixtures for tests.
