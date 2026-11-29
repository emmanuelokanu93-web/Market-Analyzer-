from datetime import datetime, timedelta, timezone
import os

import streamlit as st

from config.instruments import FX_PAIRS, INSTRUMENTS
from intelligence.data_quality import audit_history_quality
from intelligence.indicators import add_context_indicators, describe_context
from learning.paper_study import evaluate_persistence_baseline
from notifications.telegram import NotificationError, SystemEvent, send_system_notification
from market_data.frankfurter import (
    ReferenceRateError,
    build_cross_rates,
    build_pair_history,
    fetch_reference_history,
    fetch_reference_rates,
    freshness_label,
)

st.set_page_config(page_title="Market Analyzer", page_icon="📊", layout="wide")


@st.cache_data(ttl=21600, show_spinner=False)
def get_cached_history(pair: str, start_date, end_date):
    raw = fetch_reference_history(start_date, end_date)
    return build_pair_history(raw, pair)


st.title("Market Analyzer")
st.caption("Historical market education and paper-study dashboard")

st.warning(
    "Educational use only. This dashboard uses daily central-bank reference rates, "
    "not executable market quotes. It does not provide buy/sell instructions, "
    "capital allocation, broker access or real-money execution."
)

left, right, third = st.columns(3)
left.metric("FX pair directions", len(FX_PAIRS))
right.metric("Unique FX pairs", len(FX_PAIRS) // 2)
third.metric("Configured watchlist", len(INSTRUMENTS))

st.subheader("Latest published reference snapshot")
st.write(
    "Refresh to retrieve the newest available ECB reference observations. "
    "This is a scheduled reference-rate snapshot, not a streaming market feed, "
    "live bid/ask quote or executable price."
)
if st.button("Refresh latest published reference data"):
    st.session_state.pop("latest_reference_snapshot", None)
    try:
        with st.spinner("Retrieving the latest published reference observations..."):
            latest_rates = fetch_reference_rates()
            cross_rates = build_cross_rates(latest_rates, FX_PAIRS)
        st.session_state["latest_reference_snapshot"] = {
            "rates": latest_rates,
            "cross_rates": cross_rates,
        }
        if os.getenv("TELEGRAM_BOT_TOKEN") and os.getenv("TELEGRAM_CHAT_ID"):
            try:
                send_system_notification(
                    SystemEvent.DATA_REFRESHED,
                    f"Latest published observation date: {latest_rates['date'].max()}",
                )
                st.toast("Telegram system notification sent.")
            except NotificationError as exc:
                st.warning(f"Data refreshed, but Telegram notification failed: {exc}")
    except ReferenceRateError as exc:
        st.error(f"Latest reference data unavailable: {exc}")
    except Exception:
        st.error("Unexpected data error. No observations were accepted. Try again later.")

snapshot = st.session_state.get("latest_reference_snapshot")
if snapshot:
    snapshot_date = snapshot["rates"]["date"].max()
    snapshot_label, snapshot_detail = freshness_label(snapshot_date)
    if snapshot_label == "Recent reference rate":
        st.success(f"Snapshot status: {snapshot_label} — {snapshot_detail}")
    elif snapshot_label == "Invalid date":
        st.error(f"Snapshot rejected: {snapshot_detail}")
    else:
        st.warning(f"Snapshot status: {snapshot_label} — {snapshot_detail}")

    snapshot_pair = st.selectbox("Reference pair", FX_PAIRS, key="latest_snapshot_pair")
    selected_snapshot = snapshot["cross_rates"].loc[
        snapshot["cross_rates"]["pair"] == snapshot_pair
    ].iloc[0]
    st.metric(
        f"{snapshot_pair} — latest published reference rate",
        f"{selected_snapshot['reference_rate']:,.6f}",
        help="A derived central-bank reference rate, not a live bid, ask or executable quote.",
    )
    st.caption(
        f"Observation date: {snapshot_date} · Source: European Central Bank via Frankfurter"
    )
    st.dataframe(
        snapshot["cross_rates"].sort_values("pair"),
        use_container_width=True,
        hide_index=True,
    )
    snapshot_export = snapshot["cross_rates"].copy()
    snapshot_export["date"] = snapshot_export["date"].astype(str)
    st.download_button(
        "Export latest reference snapshot (CSV)",
        data=snapshot_export.to_csv(index=False).encode("utf-8"),
        file_name=f"market-analyzer-reference-{snapshot_date}.csv",
        mime="text/csv",
    )
else:
    st.info("No latest snapshot has been loaded in this session. Use the refresh button above.")

st.subheader("Historical FX reference-rate explorer")
st.write(
    "Source: European Central Bank observations delivered by Frankfurter. "
    "The data is daily reference information, not intraday or live trading data."
)

pair = st.selectbox("Currency pair", FX_PAIRS, index=FX_PAIRS.index("EUR/USD"))
period = st.selectbox(
    "Historical window",
    options=["3 months", "1 year", "3 years", "5 years"],
    index=1,
)
days_by_period = {"3 months": 92, "1 year": 366, "3 years": 1096, "5 years": 1827}
end_date = datetime.now(timezone.utc).date()
start_date = end_date - timedelta(days=days_by_period[period])

if st.button("Load historical chart", type="primary"):
    st.session_state.pop("history_result", None)
    try:
        with st.spinner("Loading published daily reference observations..."):
            history = get_cached_history(pair, start_date, end_date)
        st.session_state["history_result"] = {
            "pair": pair,
            "period": period,
            "history": history,
        }
    except ReferenceRateError as exc:
        st.error(f"Historical data unavailable: {exc}")
    except Exception:
        st.error("Unexpected data error. No observations were accepted. Try again later.")

result = st.session_state.get("history_result")
if result and result["pair"] == pair and result["period"] == period:
    history = result["history"]
    indicators = add_context_indicators(history)
    latest = indicators.iloc[-1]
    latest_date = latest["date"]
    label, detail = freshness_label(latest_date)

    if label == "Recent reference rate":
        st.success(f"Data status: {label} — {detail}")
    elif label == "Invalid date":
        st.error(f"Data rejected: {detail}")
    else:
        st.warning(f"Data status: {label} — {detail}")

    quality = audit_history_quality(history)
    st.subheader("Historical data quality audit")
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Structural status", quality["status"])
    q2.metric("Duplicate-date rows", quality["duplicate_dates"])
    q3.metric("Invalid-value rows", quality["invalid_values"])
    gap = quality["largest_calendar_gap_days"]
    q4.metric("Largest calendar gap", "—" if gap is None else f"{gap} days")
    for issue in quality["issues"]:
        st.write(f"• {issue}")

    st.caption(
        f"Reference date: {latest_date} · Source: European Central Bank via Frankfurter · "
        f"Observations: {len(history)}"
    )
    st.metric(
        "Latest daily reference rate",
        f"{latest['reference_rate']:,.6f}",
        help="Reference information only; not a live bid, ask or executable quote.",
    )

    chart = indicators.set_index("date")[["reference_rate", "sma_20", "sma_50"]]
    st.subheader("Historical rate and moving averages")
    st.line_chart(chart, use_container_width=True, height=340)
    st.caption("SMA 20 and SMA 50 are descriptive averages over 20 and 50 published observations.")

    st.subheader("Educational market context")
    for note in describe_context(indicators):
        st.write(f"• {note}")

    metric1, metric2, metric3 = st.columns(3)
    rsi = latest["rsi_14"]
    vol = latest["volatility_20d_annualized_pct"]
    change20 = latest["change_20d_pct"]
    metric1.metric("RSI (14)", "Not enough data" if rsi != rsi else f"{rsi:.1f}")
    metric2.metric("20-observation volatility", "Not enough data" if vol != vol else f"{vol:.2f}%")
    metric3.metric("20-observation change", "Not enough data" if change20 != change20 else f"{change20:+.2f}%")

    with st.expander("Detailed observations"):
        detail = indicators.copy()
        detail["date"] = detail["date"].astype(str)
        st.dataframe(detail, use_container_width=True, hide_index=True)
        st.download_button(
            "Export historical analysis (CSV)",
            data=detail.to_csv(index=False).encode("utf-8"),
            file_name=f"market-analyzer-{pair.replace('/', '-')}-{period.replace(' ', '-')}.csv",
            mime="text/csv",
        )

    st.subheader("Paper-only educational benchmark")
    benchmark = evaluate_persistence_baseline(history)
    if benchmark["directional_accuracy_pct"] is None:
        st.info(benchmark["description"])
    else:
        st.metric(
            "Historical direction-persistence accuracy",
            f"{benchmark['directional_accuracy_pct']:.1f}%",
            help="A retrospective statistical comparison, not a forecast or trading result.",
        )
        st.caption(f"Evaluated observations: {benchmark['observations']}")
        st.write(benchmark["description"])
    st.warning(
        "This benchmark does not simulate trades, fees, slippage, leverage, position sizes "
        "or capital returns. Its historical accuracy does not predict future performance."
    )
elif result:
    st.info("The displayed history belongs to a different selection. Load the selected pair and period.")

st.subheader("Data coverage and feature status")
st.markdown(
    """
    | Feature | Current status |
    |---|---|
    | Historical daily FX reference charts | Available |
    | Descriptive indicators and context | Available |
    | Paper-only statistical benchmark | Available |
    | Intraday/live executable FX prices | Not connected |
    | Gold and silver reference prices | Not connected |
    | Actionable buy/sell trading signals | Not provided |
    | Capital allocation or profit-maximising instructions | Not provided |
    | Broker execution | Disabled |
    """
)

st.caption(
    "The FX watchlist contains 28 unique pairs in both quote directions. "
    "Gold (XAU/USD) and silver (XAG/USD) remain listed as future research coverage, "
    "but no prices are fabricated when a verified source is unavailable."
)

with st.expander("Market universe"):
    st.write(", ".join(INSTRUMENTS))

st.subheader("How to interpret this dashboard")
st.markdown(
    """
    - A moving average summarises past observations; it does not predict the next rate.
    - RSI describes the balance of recent positive and negative changes; it is not a standalone decision rule.
    - Historical volatility describes variability in the selected sample; it is not a risk forecast.
    - The paper benchmark checks a simple historical pattern and deliberately has no capital or trade simulation.
    - Central-bank reference rates are not intended for transaction use.
    """
)
