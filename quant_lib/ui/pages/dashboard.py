"""Dashboard page: NAV curve, positions table, trade log."""

import streamlit as st

from quant_lib.account.account_manager import AccountManager
from quant_lib.config import ACCOUNT_DB_PATH, DEFAULT_INITIAL_CAPITAL
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.ui.data_loading import load_dashboard_data


def render_dashboard(account: AccountManager) -> None:
    """Render the dashboard with NAV chart, positions, and trade history."""
    st.header("Dashboard")

    nav, positions, trades = load_dashboard_data(account)

    if nav.empty:
        st.info("No NAV history yet. Run a backtest or paper trading session first.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total NAV", f"¥{nav['total_asset'].iloc[-1]:,.2f}")
    with col2:
        total_return = (nav["total_asset"].iloc[-1] / account.initial_capital - 1) * 100
        st.metric("Total Return", f"{total_return:+.2f}%")
    with col3:
        if not positions.empty:
            st.metric("Positions", str(len(positions)))

    st.subheader("NAV Curve")
    st.line_chart(nav.set_index("nav_date")["total_asset"])

    if not positions.empty:
        st.subheader("Current Positions")
        st.dataframe(positions, use_container_width=True)

    if not trades.empty:
        st.subheader("Trade History")
        st.dataframe(trades, use_container_width=True)


if __name__ == "__main__":
    cost_model = AShareCostModel()
    account = AccountManager(
        db_path=ACCOUNT_DB_PATH,
        cost_model=cost_model,
        initial_capital=DEFAULT_INITIAL_CAPITAL,
    )
    render_dashboard(account)
