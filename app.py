import os
from datetime import datetime, timezone

import streamlit as st

from config.instruments import FX_PAIRS, INSTRUMENTS
from market_data.twelve_data import (
    INTERVALS,
    TwelveDataError,
    fetch_time_series,
    freshness_label,
)

st.set_page_config(page_title="Market Analyzer", page_icon="📊", layout="wide")


@st.cache_data(ttl=60, show_spinner=False)
def get_cached_candles(symbol: str, interval: str, api_key: str):
    """Cache identical requests briefly to conserve the provider's free quota."""
    return fetch_time_series(symbol, interval, api_key, outputsize=100)


st.title("Market Analyzer")
st.caption("Educational market-data research workspace")

st.warning(
    "For education and paper research only. No broker connection, trade execution, "
    "personalized financial advice, or real-money trading features are provided."
)

with st.sidebar:
    st.header("Data connection")
    st.caption("Provider: Twelve Data — free Basic plan, subject to its current limits and terms.")
    env_key = os.getenv("TWELVE_DATA_API_KEY", "")
    try:
        secret_key = st.secrets.get("TWELVE_DATA_API_KEY", "")
    except Exception:
        secret_key = ""
    api_key = st.text_input(
        "Twelve Data API key",
        value=env_key or secret_key,
        type="password",
        help="Used only for this session. Never paste your key into GitHub or share it.",
    )
    st.caption("No automatic polling. Each uncached request uses provider quota.")
    st.divider()
    st.caption("Keep this dashboard private for personal/internal use under the free-plan terms.")

if st.session_state.get("_active_api_key") != api_key:
    st.session_state.pop("market_data_result", None)
    st.session_state["_active_api_key"] = api_key

left, right, third = st.columns(3)
left.metric("FX pair directions", len(FX_PAIRS))
right.metric("Unique FX pairs", len(FX_PAIRS) // 2)
third.metric("Initial instruments", len(INSTRUMENTS))

st.subheader("Market data")
if not api_key:
    st.info(
        "Not connected. Add an API key from an account whose terms permit your use. "
        "The app will not invent prices or observations."
    )
else:
    pair = st.selectbox("FX pair", FX_PAIRS, index=FX_PAIRS.index("EUR/USD"))
    interval = st.selectbox("Candle interval", INTERVALS, index=INTERVALS.index("1h"))
    if st.button("Fetch / refresh candles", type="primary"):
        st.session_state.pop("market_data_result", None)
        try:
            with st.spinner("Requesting market data..."):
                candles = get_cached_candles(pair, interval, api_key)
            st.session_state["market_data_result"] = {
                "pair": pair,
                "interval": interval,
                "candles": candles,
                "retrieved_at": datetime.now(timezone.utc).isoformat(),
            }
        except TwelveDataError as exc:
            st.error(f"Data request failed: {exc}")
        except Exception:
            st.error("Unexpected data error. No data was accepted. Check the connection and try again.")

    result = st.session_state.get("market_data_result")
    if result and result["pair"] == pair and result["interval"] == interval:
        candles = result["candles"]
        latest = candles.iloc[-1]
        label, detail = freshness_label(latest["datetime"], interval)
        st.caption(
            f"Provider: Twelve Data · Retrieved: {result['retrieved_at']} · "
            f"Candle time: {latest['datetime'].isoformat()}"
        )
        if label == "Invalid timestamp":
            st.error(f"Data rejected: {detail}")
        else:
            if label == "Fresh":
                st.success(f"Data status: {label} — {detail}")
            else:
                st.warning(f"Data status: {label} — {detail}")
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Latest close", f"{latest['close']:,.5f}")
            m2.metric("Open", f"{latest['open']:,.5f}")
            m3.metric("High", f"{latest['high']:,.5f}")
            m4.metric("Low", f"{latest['low']:,.5f}")
            st.line_chart(candles.set_index("datetime")[["close"]], height=280)
            with st.expander("Candle data"):
                display = candles.copy()
                display["datetime"] = display["datetime"].astype(str)
                st.dataframe(display, use_container_width=True, hide_index=True)
            st.caption("Provider-supplied candles for study, not a trading recommendation.")

st.subheader("Coverage and limitations")
st.write(
    "FX is the first connected asset class. Gold (XAU/USD) and silver (XAG/USD) "
    "are not requested by this free-plan adapter because commodity market-data "
    "entitlement is not included in the provider's Basic plan comparison."
)
st.write(
    "The configured FX universe is a requested watchlist, not a guarantee that "
    "every pair is available under the free entitlement. Unsupported pairs show "
    "the provider's error; the app never substitutes estimates."
)

with st.expander("Market universe"):
    st.write(", ".join(INSTRUMENTS))

st.subheader("Next development steps")
st.markdown(
    """
    1. Validate selected symbols and intervals against the provider account.
    2. Add local SQLite storage and data provenance.
    3. Add educational market-context explanations.
    4. Add paper-only outcome tracking and validation.
    """
)
