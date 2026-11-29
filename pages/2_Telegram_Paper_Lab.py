from datetime import datetime, timezone
import pandas as pd
import streamlit as st
from telegram_paper.engine import PaperQuote, evaluate_for_paper, decision_to_dict
from telegram_paper.compare import compare_paper_paths
from telegram_paper.signals import parse_signal
from telegram_paper.storage import list_events, save_signal

st.set_page_config(page_title="Telegram Paper Lab", page_icon="🧪", layout="wide")
st.title("Telegram Signal — Paper Execution Lab")
st.caption("Signal intake, validation and simulated fills only. No cTrader connection or live orders.")
st.warning("Paper-only environment. Use synthetic prices and abstract paper units. The ECB daily reference feed is not an intraday execution feed.")

st.subheader("1. Test a signal")
raw = st.text_area("Paste structured JSON or free-text Telegram signal",
    placeholder='{"symbol":"EURUSD","side":"BUY","entry":1.08,"stop_loss":1.07,"take_profit":1.10,"probability":0.72}\nBUY EUR/USD ENTRY 1.0800 SL 1.0700 TP 1.1000 PROB 72%',
    height=130)
if st.button("Parse and archive signal"):
    try:
        parsed = parse_signal(raw)
        record = {"symbol": parsed.symbol, "side": parsed.side, "entry": parsed.entry,
            "stop_loss": parsed.stop_loss, "take_profit": parsed.take_profit,
            "provider_probability": parsed.provider_probability, "format_type": parsed.format_type}
        save_signal(raw, "manual_test", datetime.now(timezone.utc).isoformat(), parsed=record)
        st.success(f"Parsed {parsed.format_type} signal for {parsed.symbol}.")
        st.json(record)
    except ValueError as exc:
        save_signal(raw, "manual_test", datetime.now(timezone.utc).isoformat(), parse_error=str(exc))
        st.error(str(exc))

st.divider()
st.subheader("2. Simulate against a synthetic quote")
st.caption("Controlled test input only; this is not a live market price.")
symbol = st.text_input("Synthetic quote symbol", value="EURUSD").upper().replace("/", "")
bid = st.number_input("Synthetic bid", min_value=0.000001, value=1.0800, format="%.6f")
ask = st.number_input("Synthetic ask", min_value=0.000001, value=1.0802, format="%.6f")
units = st.number_input("Abstract paper units", min_value=1.0, max_value=1000000.0, value=1000.0, step=100.0)
max_spread = st.number_input("Maximum synthetic spread", min_value=0.000001, value=0.0005, format="%.6f")
signal_text = st.text_area("Signal to evaluate", key="simulation_signal", placeholder="BUY EUR/USD ENTRY 1.0800 SL 1.0700 TP 1.1000")
if st.button("Run paper simulation"):
    try:
        signal = parse_signal(signal_text)
        quote = PaperQuote(symbol, bid, ask, datetime.now(timezone.utc), "synthetic", True)
        decision = evaluate_for_paper(signal, quote, max_spread=max_spread, hypothetical_units=units)
        st.json(decision_to_dict(decision))
        st.info("SIMULATED means only a paper record. No broker order was sent.")
    except ValueError as exc:
        st.error(str(exc))

st.divider()
st.subheader("3. Compare provider direction with independent paper view")
st.caption("Compare two simulated paths on the same synthetic quote. The independent direction is a research input, not an AI prediction. Opposite-direction stop and target levels are swapped only to create a controlled comparison.")
independent_side = st.selectbox("Independent research direction", ["BUY", "SELL"], index=1)
if st.button("Compare both paper paths"):
    try:
        signal = parse_signal(signal_text)
        quote = PaperQuote(symbol, bid, ask, datetime.now(timezone.utc), "synthetic", True)
        comparison = compare_paper_paths(signal, independent_side, quote,
            max_spread=max_spread, hypothetical_units=units)
        st.write("Directions agree:", comparison.directions_agree)
        left, right = st.columns(2)
        with left:
            st.markdown("**Provider signal path**")
            st.json(decision_to_dict(comparison.provider_path))
        with right:
            st.markdown("**Independent research path**")
            st.json(decision_to_dict(comparison.independent_path))
        st.info("Separate paper outcomes only. No recommendation or broker order is produced.")
    except ValueError as exc:
        st.error(str(exc))

st.divider()
st.subheader("4. Telegram intake and audit history")
st.write("The separate receiver reads group/supergroup messages and channel posts. It requires an explicit chat-ID allowlist and stores messages locally in SQLite.")
events = list_events(100)
if events:
    frame = pd.DataFrame(events)
    st.dataframe(frame[["id", "source_kind", "received_at", "parse_status", "status", "raw_text"]],
                 use_container_width=True, hide_index=True)
else:
    st.info("No messages or test signals have been archived yet.")
st.caption("Provider probability is stored as an unverified claim and never changes simulated size. Nanosecond timestamps measure software timing resolution, not market prediction accuracy or broker execution speed.")
