"""Tests for quant_lib.factors.registry — FactorRegistry."""

import os

import pytest

from quant_lib.factors.registry import FactorLoadError, FactorRegistry


VALID_FACTOR_CODE = """
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df['close'] / df['close'].shift(20) - 1
"""

INVALID_FACTOR_CODE = """
def some_other_name(df):
    return df['close']
"""


class TestDiscover:
    def test_returns_py_files_from_dir(self, tmp_path):
        (tmp_path / "test_a.py").write_text(VALID_FACTOR_CODE)
        (tmp_path / "test_b.py").write_text(VALID_FACTOR_CODE)
        (tmp_path / "not_a_factor.txt").write_text("hello")
        registry = FactorRegistry(str(tmp_path))
        names = registry.discover()
        assert set(names) == {"test_a", "test_b"}

    def test_excludes_init_files(self, tmp_path):
        (tmp_path / "__init__.py").write_text("")
        (tmp_path / "real_factor.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        names = registry.discover()
        assert names == ["real_factor"]

    def test_returns_empty_list_for_empty_dir(self, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        assert registry.discover() == []


class TestLoadFactor:
    def test_loads_valid_factor_and_returns_function(self, tmp_path):
        (tmp_path / "mom.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        func = registry.load_factor("mom")
        assert callable(func)

    def test_raises_when_module_has_no_compute_factor(self, tmp_path):
        (tmp_path / "bad.py").write_text(INVALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        with pytest.raises(FactorLoadError):
            registry.load_factor("bad")

    def test_raises_when_factor_fails_validation(self, tmp_path):
        (tmp_path / "bad.py").write_text(
            "def compute_factor(a, b, c):\n    return a\n"
        )
        registry = FactorRegistry(str(tmp_path))
        with pytest.raises(FactorLoadError):
            registry.load_factor("bad")


class TestInjectFactor:
    def test_writes_code_to_file(self, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        path = registry.inject_factor("llm_test", VALID_FACTOR_CODE)
        assert os.path.isfile(path)
        assert path.endswith("llm_test.py")

    def test_injected_factor_is_loadable(self, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        registry.inject_factor("llm_test", VALID_FACTOR_CODE)
        func = registry.load_factor("llm_test")
        assert callable(func)

    def test_raises_on_invalid_code(self, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        with pytest.raises(FactorLoadError):
            registry.inject_factor("bad", INVALID_FACTOR_CODE)


class TestListFactors:
    def test_returns_metadata_for_discovered_factors(self, tmp_path):
        (tmp_path / "mom.py").write_text(VALID_FACTOR_CODE)
        registry = FactorRegistry(str(tmp_path))
        info = registry.list_factors()
        assert len(info) == 1
        assert info[0]["name"] == "mom"
        assert "file_path" in info[0]
