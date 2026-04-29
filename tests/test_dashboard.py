"""Tests for quant_lib.ui.pages.dashboard — dashboard page rendering."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quant_lib.account.account_manager import AccountManager
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.ui.data_loading import load_dashboard_data


class TestDashboardLogic:
    """Unit tests for data transformation logic used by the dashboard page."""

    def test_dashboard_data_for_account_with_trades(self, tmp_path):
        cost_model = AShareCostModel()
        am = AccountManager(
            db_path=str(tmp_path / "test.sqlite"),
            cost_model=cost_model,
            initial_capital=1_000_000.0,
        )
        am.execute_trade("2024-06-12", "000001", "BUY", 10.0, 10000)
        am.mark_to_market("2024-06-14", {"000001": 12.0})
        am.record_daily_nav("2024-06-14")

        nav, positions, trades = load_dashboard_data(am)
        assert isinstance(nav, pd.DataFrame)
        assert len(nav) > 0
        assert len(positions) > 0
        assert "000001" in positions["symbol"].values
        assert len(trades) == 1

    def test_dashboard_handles_empty_account(self, tmp_path):
        cost_model = AShareCostModel()
        am = AccountManager(
            db_path=str(tmp_path / "test.sqlite"),
            cost_model=cost_model,
        )
        nav, positions, trades = load_dashboard_data(am)
        assert len(nav) == 0
        assert len(positions) == 0
        assert len(trades) == 0


class TestDashboardRendering:
    """Integration tests using Streamlit AppTest."""

    def test_dashboard_page_renders_without_error(self):
        """Verify the dashboard script can be loaded and rendered without crashing."""
        at = AppTest.from_string("""
import streamlit as st
from quant_lib.account.account_manager import AccountManager
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.ui.pages.dashboard import render_dashboard

cost_model = AShareCostModel()
am = AccountManager(db_path=":memory:", cost_model=cost_model)
render_dashboard(am)
""")
        at.run()
        assert not at.exception

    def test_dashboard_has_title(self):
        """Verify the dashboard renders a header."""
        at = AppTest.from_string("""
import streamlit as st
from quant_lib.account.account_manager import AccountManager
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.ui.pages.dashboard import render_dashboard

cost_model = AShareCostModel()
am = AccountManager(db_path=":memory:", cost_model=cost_model)
am.execute_trade("2024-06-12", "000001", "BUY", 10.0, 10000)
am.mark_to_market("2024-06-14", {"000001": 12.0})
am.record_daily_nav("2024-06-14")
render_dashboard(am)
""")
        at.run()
        assert not at.exception
        assert len(at.header) > 0
