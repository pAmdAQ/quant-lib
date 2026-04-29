"""因子回测页面：因子选择、日期区间、回测触发."""

import datetime

import streamlit as st

from quant_lib.config import (
    ACCOUNT_DB_PATH,
    CACHE_DIR,
    DB_PATH,
    DEFAULT_INITIAL_CAPITAL,
    FACTORS_DIR,
)
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import (
    load_backtest_results,
    load_factor_list,
    save_backtest_history,
)


def render_factor_view() -> None:
    """渲染因子回测页面，包含因子选择器和指标展示."""
    st.header("因子回测")

    registry = FactorRegistry(FACTORS_DIR)
    factors = load_factor_list(registry)

    if not factors:
        st.warning("未找到因子脚本，请在 factors/ 目录下添加 .py 文件。")
        return

    factor_name = st.selectbox("选择因子", factors)

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("开始日期", value=datetime.date(2024, 1, 1))
    with col2:
        end_date = st.date_input("结束日期")

    top_n = st.slider("持仓数量", min_value=1, max_value=30, value=10)

    if st.button("开始回测", type="primary"):
        dm = DataManager(DB_PATH)
        executor = FactorExecutor(dm, registry, CACHE_DIR)

        with st.spinner("回测运行中..."):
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

        save_backtest_history(
            db_path=ACCOUNT_DB_PATH,
            factor_name=factor_name,
            start_date=str(start_date),
            end_date=str(end_date),
            top_n=top_n,
            metrics=metrics,
            trade_count=len(trades) if trades is not None else 0,
        )

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("年化收益", f"{metrics['cagr']:.2%}")
        with col2:
            st.metric("夏普比率", f"{metrics['sharpe_ratio']:.2f}")
        with col3:
            st.metric("最大回撤", f"{metrics['max_drawdown']:.2%}")
        with col4:
            st.metric("年化波动", f"{metrics['annualized_volatility']:.2%}")

        if not nav.empty:
            st.line_chart(nav)


if __name__ == "__main__":
    render_factor_view()
