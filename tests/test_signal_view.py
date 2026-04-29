"""Tests for quant_lib.ui.pages.signal_view — signal display page."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import load_signal_data

VALID_FACTOR_CODE = """
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df['close'].groupby('symbol').pct_change(2)
"""


class TestSignalViewLogic:
    def test_load_signals_for_date(self, sample_bars_df, tmp_path):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        (tmp_path / "test_factor.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm, registry, str(cache_dir))

        signals = load_signal_data(
            dm, registry, executor,
            date="2024-06-14",
            factor_name="test_factor",
            top_n=3,
        )
        assert isinstance(signals, pd.DataFrame)
        if not signals.empty:
            assert "symbol" in signals.columns
            assert "action" in signals.columns
            assert "rank" in signals.columns

    def test_load_signals_respects_top_n(self, sample_bars_df, tmp_path):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        (tmp_path / "test_factor.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm, registry, str(cache_dir))

        signals = load_signal_data(
            dm, registry, executor,
            date="2024-06-14",
            factor_name="test_factor",
            top_n=2,
        )
        assert len(signals) <= 2

    def test_empty_universe_handled(self, sample_bars_df, tmp_path):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        (tmp_path / "test_factor.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm, registry, str(cache_dir))

        signals = load_signal_data(
            dm, registry, executor,
            date="2099-12-31",
            factor_name="test_factor",
            top_n=5,
        )
        assert len(signals) == 0


class TestSignalViewRendering:
    def test_signal_view_page_renders_without_error(self):
        at = AppTest.from_string("""
import streamlit as st
from quant_lib.ui.pages.signal_view import render_signal_view

render_signal_view()
""")
        at.run()
        assert not at.exception
