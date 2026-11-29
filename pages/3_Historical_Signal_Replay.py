from datetime import datetime, timezone
import json

import pandas as pd
import streamlit as st

from telegram_paper.replay import (
    ReplayDataError, outcome_to_dict, replay_signal, replay_comparison, summarise_outcomes,
)
from telegram_paper.signals import parse_signal

st.set_page_config(page_title="Historical Signal Replay", page_icon="📚", layout="wide")
st.title("Historical Signal Replay")
st.caption("Educational, hypothetical replay only. No live prices, recommendations, broker connection or orders.")
st.warning(
    "Use a historical OHLC CSV whose timestamps are bar-open times. The engine enters "
    "at the first bar opening strictly after each signal timestamp and does not inspect "
    "that entry bar for exits. This is not a live market feed or proof of future performance."
)

st.subheader("1. Upload historical bars")
uploaded = st.file_uploader("CSV with timestamp, open, high, low, close and symbol columns", type=["csv"])
st.caption("Timestamps must include a timezone (preferably UTC). Each row represents one bar and its timestamp is the bar OPEN.")
st.subheader("2. Enter archived signals")
signals_text = st.text_area(
    "One JSON signal per line",
    value='{"timestamp":"2025-01-02T10:01:00Z","symbol":"EURUSD","side":"BUY","entry":1.08,"stop_loss":1.07,"take_profit":1.10}',
    height=150,
    help="Use the original signal timestamp, including timezone. Do not enter a timestamp reconstructed from later information."
)
max_bars = st.number_input("Maximum post-entry bars to observe", min_value=1, max_value=10000, value=100)
cost_bps = st.number_input("Assumed total cost (basis points)", min_value=0.0, max_value=500.0, value=0.0, step=0.5)
st.caption("Costs are user-entered hypothetical assumptions, not measured spreads, commissions or broker fees.")

if st.button("Run historical paper replay", type="primary"):
    if uploaded is None:
        st.error("Upload a historical OHLC CSV first.")
    else:
        try:
            frame = pd.read_csv(uploaded)
            required = {"timestamp", "open", "high", "low", "close", "symbol"}
            missing = required - set(frame.columns.str.lower())
            if missing:
                raise ReplayDataError("CSV is missing columns: " + ", ".join(sorted(missing)))
            frame.columns = frame.columns.str.lower()
            bars_by_symbol = {}
            for symbol, group in frame.groupby(frame["symbol"].astype(str).str.upper().str.replace("/", "", regex=False)):
                bars_by_symbol[symbol] = group[["timestamp", "open", "high", "low", "close"]].to_dict("records")
            parsed = []
            for line_number, line in enumerate(signals_text.splitlines(), start=1):
                if not line.strip():
                    continue
                payload = json.loads(line)
                signal = parse_signal(json.dumps(payload))
                parsed.append((signal, payload.get("timestamp"), payload.get("independent_side")))
            if not parsed:
                raise ReplayDataError("Enter at least one archived signal.")
            outcomes = []
            report_rows = []
            for signal, timestamp, independent_side in parsed:
                if not timestamp:
                    raise ReplayDataError("Every signal needs its original timestamp.")
                historical_bars = bars_by_symbol.get(signal.symbol, [])
                if independent_side:
                    comparison = replay_comparison(
                        signal, independent_side, timestamp, historical_bars,
                        max_bars=int(max_bars), assumed_cost_bps=float(cost_bps),
                    )
                    outcomes.extend([comparison.provider_path, comparison.independent_path])
                    provider_row = outcome_to_dict(comparison.provider_path)
                    provider_row["research_path"] = "provider"
                    independent_row = outcome_to_dict(comparison.independent_path)
                    independent_row["research_path"] = "independent"
                    report_rows.extend([provider_row, independent_row])
                else:
                    outcome = replay_signal(
                        signal, timestamp, historical_bars,
                        max_bars=int(max_bars), assumed_cost_bps=float(cost_bps),
                    )
                    outcomes.append(outcome)
                    row = outcome_to_dict(outcome)
                    row["research_path"] = "provider"
                    report_rows.append(row)
            summary = summarise_outcomes(outcomes)
            st.subheader("Replay summary")
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Signals", summary["signals_total"])
            c2.metric("Measured outcomes", summary["measured_outcomes"])
            c3.metric("Positive outcome rate", "—" if summary["positive_outcome_rate_pct"] is None else f'{summary["positive_outcome_rate_pct"]:.1f}%')
            c4.metric("Mean net change", "—" if summary["mean_net_return_pct"] is None else f'{summary["mean_net_return_pct"]:.3f}%')
            st.write("Outcome status counts", summary["status_counts"])
            st.dataframe(pd.DataFrame(report_rows), use_container_width=True, hide_index=True)
            report = pd.DataFrame(report_rows).to_csv(index=False).encode("utf-8")
            st.download_button("Download replay outcomes CSV", report, "historical_paper_replay.csv", "text/csv")
            st.json(summary)
            st.info("All figures are hypothetical historical study outputs. Ambiguous bars and missing data are excluded from measured-outcome denominators.")
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            st.error(f"Replay stopped: {exc}")

st.divider()
st.caption('For paired comparison, add "independent_side": "BUY" or "SELL" to a signal JSON line. This is a separately supplied research direction, not an AI prediction. The existing ECB/Frankfurter dataset contains daily reference observations, not executable intraday OHLC bars.')
