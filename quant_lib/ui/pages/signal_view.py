"""Signal view page: display next-day trading signals."""

import datetime

import streamlit as st

from quant_lib.config import CACHE_DIR, DB_PATH, FACTORS_DIR
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import load_factor_list, load_signal_data


def render_signal_view() -> None:
    """Render the signal view showing BUY/SELL recommendations."""
    st.header("Trading Signals")

    registry = FactorRegistry(FACTORS_DIR)
    factors = load_factor_list(registry)

    if not factors:
        st.warning(f"No factor scripts found in `{FACTORS_DIR}/`.")
        return

    col1, col2 = st.columns(2)
    with col1:
        selected_factor = st.selectbox("Factor", factors)
    with col2:
        signal_date = st.date_input("Signal Date", value=datetime.date.today())

    top_n = st.slider("Max Signals", min_value=1, max_value=30, value=10)

    if st.button("Generate Signals", type="primary"):
        dm = DataManager(DB_PATH)
        executor = FactorExecutor(dm, registry, CACHE_DIR)

        with st.spinner(f"Generating signals for {signal_date}..."):
            signals = load_signal_data(
                dm, registry, executor,
                date=str(signal_date),
                factor_name=selected_factor,
                top_n=top_n,
            )

        if signals.empty:
            st.info(f"No signals generated for {signal_date}.")
            return

        st.success(f"Generated {len(signals)} signals")

        buys = signals[signals["action"] == "BUY"]
        sells = signals[signals["action"] == "SELL"]

        if not buys.empty:
            st.subheader("Buy Signals")
            st.dataframe(buys[["symbol", "rank", "factor_value"]], use_container_width=True)

        if not sells.empty:
            st.subheader("Sell Signals")
            st.dataframe(sells[["symbol", "rank", "factor_value"]], use_container_width=True)


if __name__ == "__main__":
    render_signal_view()
