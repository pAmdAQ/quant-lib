"""Tests for quant_lib.engine.constraints — trading constraints filter."""

import pandas as pd
import pytest

from quant_lib.engine.constraints import Constraints


@pytest.fixture
def universe_df():
    return pd.DataFrame({
        "symbol": ["000001", "000002", "000003", "000004", "000005"],
        "symbol_name": ["stock_a", "stock_b", "stock_c", "stock_d", "stock_e"],
        "adj_close": [10.0, 20.0, 30.0, 40.0, 50.0],
        "is_st": [False, True, False, False, False],
        "is_suspended": [False, False, True, False, False],
        "is_limit_up": [False, False, False, True, False],
        "is_limit_down": [False, False, False, False, True],
    })


@pytest.fixture
def constraints():
    return Constraints()


class TestBuyable:
    def test_buyable_returns_all_when_no_constraints(self, constraints):
        df = pd.DataFrame({
            "symbol": ["000001", "000002"],
            "is_st": [False, False],
            "is_suspended": [False, False],
            "is_limit_up": [False, False],
        })
        result = constraints.filter_buyable(df)
        assert len(result) == 2

    def test_filters_out_st_stocks(self, constraints, universe_df):
        result = constraints.filter_buyable(universe_df)
        assert "000002" not in result["symbol"].values

    def test_filters_out_suspended_stocks(self, constraints, universe_df):
        result = constraints.filter_buyable(universe_df)
        assert "000003" not in result["symbol"].values

    def test_filters_out_limit_up_stocks(self, constraints, universe_df):
        result = constraints.filter_buyable(universe_df)
        assert "000004" not in result["symbol"].values

    def test_keeps_limit_down_stocks_for_buy(self, constraints, universe_df):
        result = constraints.filter_buyable(universe_df)
        assert "000005" in result["symbol"].values


class TestSellable:
    def test_sellable_returns_all_when_no_constraints(self, constraints):
        df = pd.DataFrame({
            "symbol": ["000001", "000002"],
            "is_suspended": [False, False],
            "is_limit_down": [False, False],
        })
        result = constraints.filter_sellable(df)
        assert len(result) == 2

    def test_filters_out_suspended_stocks(self, constraints, universe_df):
        result = constraints.filter_sellable(universe_df)
        assert "000003" not in result["symbol"].values

    def test_filters_out_limit_down_stocks(self, constraints, universe_df):
        result = constraints.filter_sellable(universe_df)
        assert "000005" not in result["symbol"].values

    def test_keeps_st_stocks_for_sell(self, constraints, universe_df):
        result = constraints.filter_sellable(universe_df)
        assert "000002" in result["symbol"].values

    def test_keeps_limit_up_stocks_for_sell(self, constraints, universe_df):
        result = constraints.filter_sellable(universe_df)
        assert "000004" in result["symbol"].values


class TestSingleStockChecks:
    def test_is_suspended_true(self, constraints, universe_df):
        row = universe_df.iloc[2]
        assert constraints.is_suspended(row)

    def test_is_suspended_false(self, constraints, universe_df):
        row = universe_df.iloc[0]
        assert not constraints.is_suspended(row)

    def test_is_limit_up_true(self, constraints, universe_df):
        row = universe_df.iloc[3]
        assert constraints.is_limit_up(row)

    def test_is_limit_down_true(self, constraints, universe_df):
        row = universe_df.iloc[4]
        assert constraints.is_limit_down(row)
