"""Tests for quant_lib.engine.backtest_engine — BacktestEngine."""

import pandas as pd
import pytest

from quant_lib.data.data_manager import DataManager
from quant_lib.engine.backtest_engine import BacktestEngine
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry


MOM_FACTOR_CODE = """
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df['close'].groupby('symbol').pct_change(3)
"""


@pytest.fixture
def dm_with_data(sample_bars_df):
    dm = DataManager(db_path=":memory:")
    dm.ingest_bars(sample_bars_df)
    return dm


@pytest.fixture
def registry_with_factor(tmp_path):
    (tmp_path / "test_factor.py").write_text(MOM_FACTOR_CODE)
    return FactorRegistry(str(tmp_path))


@pytest.fixture
def executor(dm_with_data, registry_with_factor, tmp_path):
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    return FactorExecutor(dm_with_data, registry_with_factor, str(cache_dir))


class TestBacktestEngine:
    def test_run_returns_dict_with_expected_keys(self, dm_with_data, registry_with_factor, executor, tmp_path):
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=":memory:",
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=2,
            initial_capital=1_000_000.0,
        )
        for key in ["nav_series", "trade_log", "metrics", "positions_final"]:
            assert key in result

    def test_nav_series_is_non_empty(self, dm_with_data, registry_with_factor, executor, tmp_path):
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=":memory:",
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=2,
            initial_capital=1_000_000.0,
        )
        assert isinstance(result["nav_series"], pd.Series)
        assert len(result["nav_series"]) > 0

    def test_nav_starts_near_initial_capital(self, dm_with_data, registry_with_factor, executor, tmp_path):
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=":memory:",
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=2,
            initial_capital=1_000_000.0,
        )
        # First day NAV should be close to initial capital (may include tiny fees)
        first_nav = result["nav_series"].iloc[0]
        assert abs(first_nav - 1_000_000.0) < 1000.0

    def test_metrics_are_computed(self, dm_with_data, registry_with_factor, executor, tmp_path):
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=":memory:",
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=2,
            initial_capital=1_000_000.0,
        )
        metrics = result["metrics"]
        assert isinstance(metrics, dict)
        assert "sharpe_ratio" in metrics
        assert "max_drawdown" in metrics
        assert "cagr" in metrics

    def test_trade_log_is_dataframe(self, dm_with_data, registry_with_factor, executor, tmp_path):
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=":memory:",
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=2,
            initial_capital=1_000_000.0,
        )
        assert isinstance(result["trade_log"], pd.DataFrame)

    def test_positions_final_is_dataframe(self, dm_with_data, registry_with_factor, executor, tmp_path):
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=":memory:",
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=2,
            initial_capital=1_000_000.0,
        )
        assert isinstance(result["positions_final"], pd.DataFrame)

    def test_respects_top_n(self, dm_with_data, registry_with_factor, executor, tmp_path):
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=":memory:",
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=1,
            initial_capital=1_000_000.0,
        )
        positions = result["positions_final"]
        assert len(positions) <= 1

    def test_uses_file_based_db(self, dm_with_data, registry_with_factor, executor, tmp_path):
        """Backtest with file-based DB persists results to the given path."""
        db_path = str(tmp_path / "backtest.sqlite")
        engine = BacktestEngine(
            data_manager=dm_with_data,
            registry=registry_with_factor,
            executor=executor,
            db_path=db_path,
        )
        result = engine.run(
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            top_n=2,
            initial_capital=1_000_000.0,
        )
        assert len(result["nav_series"]) > 0
        # Verify the file-based DB was actually used (not :memory:)
        import os
        assert os.path.exists(db_path)
        assert os.path.getsize(db_path) > 0
