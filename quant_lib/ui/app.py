"""Quant-Lib Streamlit Dashboard — multi-page app entry point."""

from pathlib import Path

import streamlit as st


def main() -> None:
    st.set_page_config(
        page_title="Quant-Lib Dashboard",
        page_icon=":chart:",
        layout="wide",
    )

    st.title("Quant-Lib Dashboard")

    pages = {
        "Dashboard": "quant_lib.ui.pages.dashboard",
        "Factor Backtest": "quant_lib.ui.pages.factor_view",
        "Trading Signals": "quant_lib.ui.pages.signal_view",
    }

    with st.sidebar:
        st.header("Navigation")
        page = st.radio("Page", list(pages.keys()))

    if page == "Dashboard":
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

    elif page == "Factor Backtest":
        from quant_lib.ui.pages.factor_view import render_factor_view
        render_factor_view()

    elif page == "Trading Signals":
        from quant_lib.ui.pages.signal_view import render_signal_view
        render_signal_view()


if __name__ == "__main__":
    main()
