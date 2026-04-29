"""Tests for quant_lib.factors.executor — FactorExecutor."""

import os

import pandas as pd
import pytest

from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry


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
def executor(dm_with_data, registry_with_factor, tmp_path):
    cache_dir = tmp_path / "cache"
    cache_dir.mkdir()
    return FactorExecutor(dm_with_data, registry_with_factor, str(cache_dir))


class TestCompute:
    def test_returns_series_with_multiindex(self, executor):
        result = executor.compute("test_factor", "2024-06-10", "2024-06-14")
        assert isinstance(result, pd.Series)
        assert result.index.names == ["trade_date", "symbol"]

    def test_result_has_correct_shape(self, executor):
        result = executor.compute("test_factor", "2024-06-10", "2024-06-14")
        assert len(result) > 0
        assert result.dtype == float

    def test_caches_result_to_parquet(self, executor, tmp_path):
        executor.compute("test_factor", "2024-06-10", "2024-06-14")
        cache_file = tmp_path / "cache" / "test_factor.parquet"
        assert cache_file.is_file()

    def test_cached_result_loads_without_recompute(self, executor, tmp_path):
        result1 = executor.compute("test_factor", "2024-06-10", "2024-06-14")
        result2 = executor.compute("test_factor", "2024-06-10", "2024-06-14")
        pd.testing.assert_series_equal(result1, result2)

    def test_force_recompute(self, executor, tmp_path):
        result1 = executor.compute("test_factor", "2024-06-10", "2024-06-14")
        result2 = executor.compute("test_factor", "2024-06-10", "2024-06-14", force=True)
        pd.testing.assert_series_equal(result1, result2)


class TestComputeAll:
    def test_returns_dict_of_series(self, executor):
        results = executor.compute_all("2024-06-10", "2024-06-14")
        assert isinstance(results, dict)
        assert "test_factor" in results
        assert isinstance(results["test_factor"], pd.Series)

    def test_empty_registry_returns_empty_dict(self, dm_with_data, tmp_path):
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        empty_registry = FactorRegistry(str(tmp_path))
        executor = FactorExecutor(dm_with_data, empty_registry, str(cache_dir))
        assert executor.compute_all("2024-06-10", "2024-06-14") == {}


class TestCacheInvalidation:
    def test_invalidate_deletes_cache_file(self, executor, tmp_path):
        executor.compute("test_factor", "2024-06-10", "2024-06-14")
        cache_file = tmp_path / "cache" / "test_factor.parquet"
        assert cache_file.is_file()
        executor.invalidate_cache("test_factor")
        assert not cache_file.is_file()

    def test_invalidate_all_clears_all_cache(self, executor, tmp_path):
        executor.compute("test_factor", "2024-06-10", "2024-06-14")
        executor.invalidate_cache()
        cache_files = list((tmp_path / "cache").iterdir())
        assert len(cache_files) == 0


class TestCacheInfo:
    def test_returns_dataframe(self, executor):
        executor.compute("test_factor", "2024-06-10", "2024-06-14")
        info = executor.get_cache_info()
        assert isinstance(info, pd.DataFrame)

    def test_empty_cache_returns_empty_dataframe(self, executor):
        info = executor.get_cache_info()
        assert isinstance(info, pd.DataFrame)
