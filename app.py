import streamlit as st
from config.instruments import INSTRUMENTS, FX_PAIRS

st.set_page_config(page_title="Market Analyzer", page_icon="📊", layout="wide")

st.title("Market Analyzer")
st.caption("Market research and paper-trading workspace")

st.warning(
    "Educational research and simulation only. No live-money trading or broker order execution. "
    "No market data provider is connected yet, so this dashboard does not display prices or signals."
)

left, right = st.columns(2)
left.metric("FX pairs configured", len(FX_PAIRS))
right.metric("Markets configured", len(INSTRUMENTS))

st.subheader("Initial market universe")
st.write(", ".join(INSTRUMENTS))

st.subheader("System status")
st.info("Market data: disconnected — connect and validate a permitted free data source before analysis.")

st.subheader("Development roadmap")
st.markdown(
    """
    1. Validate free market-data sources, coverage, delays and terms.
    2. Add data freshness checks and multi-timeframe market analysis.
    3. Add transparent, evidence-based observations with calibrated confidence.
    4. Add SQLite history and paper-trading outcome evaluation.
    5. Add simulated risk controls and optional Telegram notifications.
    6. Validate changes with tests and out-of-sample paper trading.
    """
)
