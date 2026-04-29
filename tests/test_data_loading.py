"""Tests for quant_lib.ui.data_loading — pure data-fetching functions."""

import pandas as pd
import pytest

from quant_lib.account.account_manager import AccountManager
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import (
    load_dashboard_data,
    load_factor_list,
    load_backtest_results,
    load_signal_data,
)

VALID_FACTOR_CODE = """
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df['close'] / df['open'] - 1
"""


@pytest.fixture
def dm_with_data(sample_bars_df):
    dm = DataManager(db_path=":memory:")
    dm.ingest_bars(sample_bars_df)
    return dm


@pytest.fixture
def registry_with_factor(tmp_path):
    (tmp_path / "test_factor.py").write_text(VALID_FACTOR_CODE)
    return FactorRegistry(str(tmp_path))


@pytest.fixture
def account_with_trades(cost_model, tmp_path):
    am = AccountManager(
        db_path=str(tmp_path / "test.sqlite"),
        cost_model=cost_model,
        initial_capital=1_000_000.0,
    )
    am.execute_trade("2024-06-12", "000001", "BUY", 10.0, 10000, "backtest")
    am.mark_to_market("2024-06-14", {"000001": 12.0})
    am.record_daily_nav("2024-06-14")
    return am


class TestLoadDashboardData:
    def test_returns_nav_and_positions(self, account_with_trades):
        nav, positions, trades = load_dashboard_data(account_with_trades)
        assert isinstance(nav, pd.DataFrame)
        assert isinstance(positions, pd.DataFrame)
        assert isinstance(trades, pd.DataFrame)
        assert len(nav) > 0
        assert len(positions) > 0

    def test_empty_account_returns_empty_frames(self, cost_model):
        am = AccountManager(db_path=":memory:", cost_model=cost_model)
        nav, positions, trades = load_dashboard_data(am)
        assert len(nav) == 0
        assert len(positions) == 0
        assert len(trades) == 0


class TestLoadFactorList:
    def test_returns_factor_names(self, registry_with_factor):
        factors = load_factor_list(registry_with_factor)
        assert isinstance(factors, list)
        assert "test_factor" in factors

    def test_empty_registry_returns_empty_list(self, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        assert load_factor_list(registry) == []


class TestLoadBacktestResults:
    def test_returns_metrics_and_nav(self, dm_with_data, registry_with_factor, tmp_path):
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm_with_data, registry_with_factor, str(cache_dir))
        metrics, nav_series, trade_log = load_backtest_results(
            dm_with_data, registry_with_factor, executor,
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            db_path=str(tmp_path / "bt.sqlite"),
        )
        assert isinstance(metrics, dict)
        assert "cagr" in metrics
        assert isinstance(nav_series, pd.Series)
        assert isinstance(trade_log, pd.DataFrame)


class TestLoadSignalData:
    def test_returns_signals_dataframe(self, dm_with_data, registry_with_factor, tmp_path):
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm_with_data, registry_with_factor, str(cache_dir))
        signals = load_signal_data(
            dm_with_data, registry_with_factor, executor,
            date="2024-06-14",
            factor_name="test_factor",
            top_n=2,
        )
        assert isinstance(signals, pd.DataFrame)
        if not signals.empty:
            for col in ["symbol", "action", "rank"]:
                assert col in signals.columns

    def test_no_data_returns_empty_dataframe(self, dm_with_data, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm_with_data, registry, str(cache_dir))
        signals = load_signal_data(
            dm_with_data, registry, executor,
            date="2099-01-01",
            factor_name="nonexistent",
            top_n=5,
        )
        assert len(signals) == 0


class TestSaveBacktestHistory:
    def test_saves_metrics_to_db(self, tmp_path):
        import sqlite3
        from quant_lib.ui.data_loading import save_backtest_history

        db_path = str(tmp_path / "test_account.sqlite")
        save_backtest_history(
            db_path=db_path,
            factor_name="test_factor",
            start_date="2024-01-01",
            end_date="2024-06-30",
            top_n=10,
            metrics={"cagr": 0.15, "sharpe_ratio": 1.2, "max_drawdown": -0.08},
            trade_count=42,
        )

        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT * FROM backtest_history").fetchall()
        con.close()
        assert len(rows) == 1
        assert rows[0][2] == "test_factor"  # factor_name column

    def test_saves_multiple_runs(self, tmp_path):
        import sqlite3
        from quant_lib.ui.data_loading import save_backtest_history

        db_path = str(tmp_path / "test_account.sqlite")
        for i in range(3):
            save_backtest_history(
                db_path=db_path,
                factor_name=f"factor_{i}",
                start_date="2024-01-01",
                end_date="2024-06-30",
                top_n=10,
                metrics={"cagr": 0.1 * i},
                trade_count=i * 10,
            )

        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT * FROM backtest_history").fetchall()
        con.close()
        assert len(rows) == 3
