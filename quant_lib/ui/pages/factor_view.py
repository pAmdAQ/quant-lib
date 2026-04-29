"""Factor backtest page: factor selection, date range, and backtest trigger."""

import datetime

import streamlit as st

from quant_lib.config import (
    CACHE_DIR,
    DB_PATH,
    DEFAULT_INITIAL_CAPITAL,
    DEFAULT_MAX_POSITIONS,
    FACTORS_DIR,
)
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import load_backtest_results, load_factor_list


def render_factor_view() -> None:
    """Render the factor backtest page with factor selector and metrics display."""
    st.header("Factor Backtest")

    registry = FactorRegistry(FACTORS_DIR)
    factors = load_factor_list(registry)

    if not factors:
        st.warning("No factors found. Add factor scripts to the factors/ directory.")
        return

    factor_name = st.selectbox("Select Factor", factors)

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", value=datetime.date(2024, 1, 1))
    with col2:
        end_date = st.date_input("End Date")

    top_n = st.slider("Top N Positions", min_value=1, max_value=30, value=10)

    if st.button("Run Backtest", type="primary"):
        dm = DataManager(DB_PATH)
        executor = FactorExecutor(dm, registry, CACHE_DIR)

        with st.spinner("Running backtest..."):
            metrics, nav, trades = load_backtest_results(
                dm,
                registry,
                executor,
                factor_name=factor_name,
                start_date=str(start_date),
                end_date=str(end_date),
                db_path=DB_PATH,
                top_n=top_n,
                initial_capital=DEFAULT_INITIAL_CAPITAL,
            )

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("CAGR", f"{metrics['cagr']:.2%}")
        with col2:
            st.metric("Sharpe", f"{metrics['sharpe_ratio']:.2f}")
        with col3:
            st.metric("Max DD", f"{metrics['max_drawdown']:.2%}")
        with col4:
            st.metric("Ann. Vol", f"{metrics['annualized_volatility']:.2%}")

        if not nav.empty:
            st.line_chart(nav)


if __name__ == "__main__":
    render_factor_view()
