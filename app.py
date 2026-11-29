import streamlit as st

from config.instruments import FX_PAIRS, INSTRUMENTS
from market_data.frankfurter import (
    ReferenceRateError,
    build_cross_rates,
    fetch_reference_rates,
    freshness_label,
)

st.set_page_config(page_title="Market Analyzer", page_icon="📊", layout="wide")

@st.cache_data(ttl=21600, show_spinner=False)
def get_cached_reference_rates():
    """Cache daily reference data for six hours to avoid unnecessary requests."""
    return fetch_reference_rates()

st.title("Market Analyzer")
st.caption("Educational currency reference-data workspace")

st.warning(
    "For education only. These are daily central-bank reference rates, not live "
    "broker quotes or transaction prices. No trading recommendations, broker "
    "connection, order placement, or real-money execution are provided."
)

left, right, third = st.columns(3)
left.metric("FX pair directions", len(FX_PAIRS))
right.metric("Unique FX pairs", len(FX_PAIRS) // 2)
third.metric("Configured instruments", len(INSTRUMENTS))

st.subheader("Daily FX reference rates")
st.write(
    "Source: European Central Bank, retrieved through the free Frankfurter API. "
    "No API key or subscription is required."
)

if st.button("Fetch latest reference rates", type="primary"):
    get_cached_reference_rates.clear()
    st.session_state.pop("reference_rates_result", None)
    try:
        with st.spinner("Fetching the latest published reference rates..."):
            reference_rates = get_cached_reference_rates()
            cross_rates = build_cross_rates(reference_rates, FX_PAIRS)
        st.session_state["reference_rates_result"] = {
            "reference_rates": reference_rates,
            "cross_rates": cross_rates,
        }
    except ReferenceRateError as exc:
        st.error(f"Reference-data request failed: {exc}")
    except Exception:
        st.error("Unexpected data error. No rates were accepted. Try again later.")

result = st.session_state.get("reference_rates_result")
if result:
    reference_rates = result["reference_rates"]
    cross_rates = result["cross_rates"]
    rate_date = reference_rates["date"].max()
    label, detail = freshness_label(rate_date)

    if label == "Recent reference rate":
        st.success(f"Data status: {label} — {detail}")
    elif label == "Invalid date":
        st.error(f"Data rejected: {detail}")
    else:
        st.warning(f"Data status: {label} — {detail}")

    st.caption(
        f"Reference date: {rate_date} · Source: European Central Bank via Frankfurter"
    )

    selected_pair = st.selectbox("Inspect a currency pair", FX_PAIRS, index=FX_PAIRS.index("EUR/USD"))
    selected = cross_rates.loc[cross_rates["pair"] == selected_pair].iloc[0]
    st.metric("Daily reference rate", f"{selected['reference_rate']:,.6f}")
    st.caption(
        f"1 {selected_pair.split('/')[0]} = {selected['reference_rate']:,.6f} "
        f"{selected_pair.split('/')[1]} (reference rate dated {rate_date})"
    )

    st.subheader("Configured FX cross rates")
    display = cross_rates[["pair", "reference_rate", "date"]].copy()
    display["reference_rate"] = display["reference_rate"].map(lambda value: f"{value:,.6f}")
    st.dataframe(display, use_container_width=True, hide_index=True)

st.subheader("Important limitations")
st.markdown(
    """
    - These are **daily reference rates**, usually published on working days. They are not real-time market prices, bid/ask quotes, or intraday candles.
    - The European Central Bank publishes its reference rates for information purposes; using them for transactions is strongly discouraged.
    - Cross rates are mathematically derived from the EUR reference rates. They are not independently quoted market prices.
    - Gold (XAU/USD) and silver (XAG/USD) remain on the watchlist but are not included in this data feed.
    - This project is educational and simulation-only. It does not generate buy/sell instructions or connect to a broker.
    """
)

with st.expander("Market universe"):
    st.write(", ".join(INSTRUMENTS))
