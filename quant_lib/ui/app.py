"""Quant-Lib 仪表盘 — 多页面入口."""

import sys
from pathlib import Path

# Ensure project root is on sys.path for streamlit run
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st


def main() -> None:
    st.set_page_config(
        page_title="Quant-Lib 仪表盘",
        page_icon=":chart:",
        layout="wide",
    )

    st.title("Quant-Lib 仪表盘")

    pages = {
        "概览": "quant_lib.ui.pages.dashboard",
        "数据管理": "quant_lib.ui.pages.data_manager_page",
        "因子构建": "quant_lib.ui.pages.factor_builder",
        "因子回测": "quant_lib.ui.pages.factor_view",
        "交易信号": "quant_lib.ui.pages.signal_view",
    }

    with st.sidebar:
        st.header("导航")
        page = st.radio("页面", list(pages.keys()))

    if page == "概览":
        from quant_lib.account.account_manager import AccountManager
        from quant_lib.config import ACCOUNT_DB_PATH, DEFAULT_INITIAL_CAPITAL
        from quant_lib.costs.ashares import AShareCostModel
        from quant_lib.ui.pages.dashboard import render_dashboard

        Path(ACCOUNT_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        cost_model = AShareCostModel()
        account = AccountManager(
            db_path=ACCOUNT_DB_PATH,
            cost_model=cost_model,
            initial_capital=DEFAULT_INITIAL_CAPITAL,
        )
        try:
            render_dashboard(account)
        finally:
            account.con.close()

    elif page == "数据管理":
        from quant_lib.ui.pages.data_manager_page import render_data_manager_page
        render_data_manager_page()

    elif page == "因子构建":
        from quant_lib.ui.pages.factor_builder import render_factor_builder
        render_factor_builder()

    elif page == "因子回测":
        from quant_lib.ui.pages.factor_view import render_factor_view
        render_factor_view()

    elif page == "交易信号":
        from quant_lib.ui.pages.signal_view import render_signal_view
        render_signal_view()


if __name__ == "__main__":
    main()
