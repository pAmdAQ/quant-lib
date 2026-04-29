"""Tests for quant_lib.ui.pages.factor_view — factor editor + backtest trigger."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import load_backtest_results, load_factor_list

VALID_FACTOR_CODE = """
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df['close'] / df['open'] - 1
"""


class TestFactorViewLogic:
    def test_load_factors_from_registry(self, tmp_path):
        (tmp_path / "test_factor.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        factors = load_factor_list(registry)
        assert isinstance(factors, list)
        assert "test_factor" in factors

    def test_load_backtest_results_returns_metrics(self, sample_bars_df, tmp_path):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        (tmp_path / "test_factor.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm, registry, str(cache_dir))

        metrics, nav, trades = load_backtest_results(
            dm, registry, executor,
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            db_path=str(tmp_path / "bt.sqlite"),
        )
        assert "sharpe_ratio" in metrics
        assert "max_drawdown" in metrics
        assert "cagr" in metrics
        assert isinstance(nav, pd.Series)

    def test_backtest_with_no_factors_handled(self, tmp_path, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        registry = FactorRegistry(str(tmp_path))
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm, registry, str(cache_dir))

        metrics, nav, trades = load_backtest_results(
            dm, registry, executor,
            factor_name="nonexistent",
            start_date="2024-06-11",
            end_date="2024-06-14",
            db_path=str(tmp_path / "bt.sqlite"),
        )
        assert metrics["cagr"] == 0.0 or isinstance(metrics["cagr"], float)


class TestFactorViewRendering:
    def test_factor_view_page_renders_without_error(self):
        at = AppTest.from_string("""
import streamlit as st
from quant_lib.ui.pages.factor_view import render_factor_view

render_factor_view()
""")
        at.run()
        assert not at.exception
