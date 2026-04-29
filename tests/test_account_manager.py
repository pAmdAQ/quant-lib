"""Tests for quant_lib.account.account_manager — AccountManager."""

import math
import sqlite3

import pandas as pd
import pytest

from quant_lib.account.account_manager import AccountManager
from quant_lib.costs.ashares import AShareCostModel


@pytest.fixture
def cost_model():
    return AShareCostModel()


@pytest.fixture
def account(cost_model):
    return AccountManager(db_path=":memory:", cost_model=cost_model,
                         initial_capital=1_000_000.0)


class TestConstructor:
    def test_initializes_tables(self, cost_model, tmp_path):
        am = AccountManager(db_path=str(tmp_path / "test.sqlite"), cost_model=cost_model)
        con = sqlite3.connect(am.db_path)
        tables = [row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'").fetchall()]
        for name in ["account_state", "positions", "trades", "daily_nav"]:
            assert name in tables
        con.close()

    def test_sets_initial_capital(self, account):
        state = account.get_account_state()
        assert state["cash"] == 1_000_000.0
        assert state["total_asset"] == 1_000_000.0

    def test_idempotent_initialization(self, cost_model):
        AccountManager(db_path=":memory:", cost_model=cost_model)
        am = AccountManager(db_path=":memory:", cost_model=cost_model)
        assert am.get_account_state()["cash"] == 1_000_000.0


class TestExecuteTrade:
    def test_buy_increases_positions(self, account):
        result = account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        assert result["success"]
        positions = account.get_positions()
        assert "000001" in positions["symbol"].values

    def test_buy_reduces_cash(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        state = account.get_account_state()
        assert state["cash"] < 1_000_000.0

    def test_buy_records_trade(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        trades = account.get_trade_log()
        assert len(trades) == 1
        assert trades.iloc[0]["symbol"] == "000001"
        assert trades.iloc[0]["action"] == "BUY"

    def test_buy_applies_commission(self, account):
        result = account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        cost = 10.0 * 1000 * 0.00025
        assert result["commission"] == max(cost, 5.0)

    def test_sell_reduces_position(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        result = account.execute_trade("2024-06-16", "000001", "SELL", 12.0, 500)
        assert result["success"]
        positions = account.get_positions()
        pos = positions[positions["symbol"] == "000001"]
        assert pos.iloc[0]["quantity"] == 500

    def test_sell_removes_position_when_quantity_zero(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        account.execute_trade("2024-06-16", "000001", "SELL", 12.0, 1000)
        positions = account.get_positions()
        assert "000001" not in positions["symbol"].values

    def test_sell_applies_stamp_tax(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        result = account.execute_trade("2024-06-16", "000001", "SELL", 12.0, 1000)
        assert result["stamp_tax"] > 0.0

    def test_cannot_sell_unheld_stock(self, account):
        result = account.execute_trade("2024-06-15", "000001", "SELL", 10.0, 500)
        assert not result["success"]

    def test_cannot_sell_more_than_held(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        result = account.execute_trade("2024-06-16", "000001", "SELL", 12.0, 2000)
        assert not result["success"]

    def test_cannot_buy_with_insufficient_cash(self, account):
        result = account.execute_trade("2024-06-15", "000001", "BUY", 1_000_000.0, 10000)
        assert not result["success"]


class TestMarkToMarket:
    def test_updates_position_prices(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        account.mark_to_market("2024-06-16", {"000001": 12.0})
        positions = account.get_positions()
        assert positions[positions["symbol"] == "000001"].iloc[0]["current_price"] == 12.0

    def test_updates_market_value(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        account.mark_to_market("2024-06-16", {"000001": 12.0})
        positions = account.get_positions()
        assert positions[positions["symbol"] == "000001"].iloc[0]["market_value"] == 12000.0

    def test_updates_weight(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        account.mark_to_market("2024-06-16", {"000001": 12.0})
        positions = account.get_positions()
        assert positions[positions["symbol"] == "000001"].iloc[0]["weight"] > 0.0


class TestDailyNav:
    def test_records_nav_record(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        account.mark_to_market("2024-06-15", {"000001": 12.0})
        account.record_daily_nav("2024-06-15")
        nav = account.get_nav_history()
        assert len(nav) == 1
        assert nav.iloc[0]["nav_date"] == pd.Timestamp("2024-06-15")

    def test_computes_total_asset(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        account.mark_to_market("2024-06-15", {"000001": 12.0})
        account.record_daily_nav("2024-06-15")
        nav = account.get_nav_history()
        assert nav.iloc[0]["stock_value"] == 12000.0


class TestReset:
    def test_clears_all_state(self, account):
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 1000)
        account.reset()
        assert len(account.get_positions()) == 0
        assert len(account.get_trade_log()) == 0
        assert len(account.get_nav_history()) == 0
        assert account.get_account_state()["cash"] == 1_000_000.0


class TestAddToExistingPosition:
    def test_total_asset_includes_all_shares_after_adding(self, account):
        """Buying more of held stock must count old + new shares in total_asset."""
        account.execute_trade("2024-06-15", "000001", "BUY", 10.0, 500)
        account.execute_trade("2024-06-16", "000001", "BUY", 12.0, 500)

        state = account.get_account_state()
        positions = account.get_positions()
        stock_value = positions["market_value"].sum()
        expected_total = state["cash"] + stock_value
        assert math.isclose(state["total_asset"], expected_total, rel_tol=1e-9)


class TestEdgeCases:
    def test_get_positions_when_empty(self, account):
        positions = account.get_positions()
        assert isinstance(positions, pd.DataFrame)
        assert len(positions) == 0

    def test_get_nav_when_empty(self, account):
        nav = account.get_nav_history()
        assert isinstance(nav, pd.DataFrame)
        assert len(nav) == 0

    def test_get_trade_log_when_empty(self, account):
        trades = account.get_trade_log()
        assert isinstance(trades, pd.DataFrame)
        assert len(trades) == 0
