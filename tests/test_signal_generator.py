"""Tests for quant_lib.engine.signal_generator — SignalGenerator."""

import pandas as pd
import pytest

from quant_lib.engine.signal_generator import SignalGenerator


@pytest.fixture
def factor_series():
    """MultiIndex (date, symbol) Series of momentum factor values."""
    dates = pd.to_datetime(["2024-06-14", "2024-06-14", "2024-06-14",
                            "2024-06-14", "2024-06-14"])
    symbols = ["000001", "000002", "000003", "000004", "000005"]
    values = [0.15, 0.08, -0.02, 0.12, 0.03]
    index = pd.MultiIndex.from_arrays([dates, symbols], names=["trade_date", "symbol"])
    return pd.Series(values, index=index)


@pytest.fixture
def universe_df():
    return pd.DataFrame({
        "symbol": ["000001", "000002", "000003", "000004", "000005"],
        "adj_close": [10.0, 20.0, 30.0, 40.0, 50.0],
        "is_st": [False, False, False, False, False],
        "is_suspended": [False, False, False, False, False],
        "is_limit_up": [False, False, False, False, False],
        "is_limit_down": [False, False, False, False, False],
    })


class TestGenerate:
    def test_returns_dataframe_with_expected_columns(self, factor_series, universe_df):
        sg = SignalGenerator()
        result = sg.generate(factor_series, date="2024-06-14", universe=universe_df)
        assert isinstance(result, pd.DataFrame)
        for col in ["symbol", "action", "rank", "factor_value"]:
            assert col in result.columns

    def test_ranks_stocks_by_factor_value(self, factor_series, universe_df):
        sg = SignalGenerator()
        result = sg.generate(factor_series, date="2024-06-14", universe=universe_df)
        assert result.iloc[0]["rank"] == 1
        assert result.iloc[0]["symbol"] == "000001"

    def test_buys_top_n_stocks(self, factor_series, universe_df):
        sg = SignalGenerator(top_n=2)
        result = sg.generate(factor_series, date="2024-06-14", universe=universe_df)
        assert len(result) == 2
        assert (result["action"] == "BUY").all()

    def test_sells_held_stocks_not_in_top_n(self, factor_series, universe_df):
        sg = SignalGenerator(top_n=2)
        result = sg.generate(
            factor_series, date="2024-06-14", universe=universe_df,
            current_positions=["000002", "000005"],
        )
        sells = result[result["action"] == "SELL"]
        assert len(sells) > 0
        assert "000002" in sells["symbol"].values or "000005" in sells["symbol"].values

    def test_constrains_max_positions(self, factor_series, universe_df):
        sg = SignalGenerator(top_n=10, max_positions=3)
        result = sg.generate(factor_series, date="2024-06-14", universe=universe_df)
        assert len(result) <= 3

    def test_filters_limit_up_from_buy(self, factor_series, universe_df):
        universe_df.loc[0, "is_limit_up"] = True  # 000001 is top-ranked
        sg = SignalGenerator(top_n=3)
        result = sg.generate(factor_series, date="2024-06-14", universe=universe_df)
        assert "000001" not in result[result["action"] == "BUY"]["symbol"].values

    def test_holds_existing_positions_in_top_n(self, factor_series, universe_df):
        sg = SignalGenerator(top_n=3)
        result = sg.generate(
            factor_series, date="2024-06-14", universe=universe_df,
            current_positions=["000001"],
        )
        buys = result[result["action"] == "BUY"]
        assert "000001" not in buys["symbol"].values


class TestNoDataEdgeCases:
    def test_empty_factor_returns_empty_df(self):
        sg = SignalGenerator()
        empty = pd.Series(dtype=float, index=pd.MultiIndex.from_arrays(
            [[], []], names=["trade_date", "symbol"]))
        result = sg.generate(empty, date="2024-06-14",
                           universe=pd.DataFrame(columns=["symbol"]))
        assert len(result) == 0

    def test_empty_universe_returns_empty_df(self, factor_series):
        sg = SignalGenerator()
        result = sg.generate(factor_series, date="2024-06-14",
                           universe=pd.DataFrame(columns=["symbol"]))
        assert len(result) == 0
