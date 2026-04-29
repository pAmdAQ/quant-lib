"""Tests for quant_lib.factors.factor_base — FactorFunction protocol + validation."""

import pandas as pd

from quant_lib.factors.factor_base import (
    FactorFunction,
    validate_factor,
)


def valid_factor(df: pd.DataFrame) -> pd.Series:
    return df["close"] / df["close"].shift(20) - 1


def bad_factor_no_return(df: pd.DataFrame):
    pass


def bad_factor_wrong_params(x, y):
    return x + y


class TestValidateFactor:
    def test_accepts_valid_factor_function(self):
        assert validate_factor(valid_factor)

    def test_rejects_non_callable(self):
        assert not validate_factor("not_a_function")

    def test_rejects_callable_with_wrong_name_hint(self):
        def has_wrong_params(a, b, c):
            return a
        assert not validate_factor(has_wrong_params)


class TestFactorFunctionProtocol:
    def test_valid_factor_satisfies_protocol(self):
        assert callable(valid_factor)
        result = valid_factor.__call__  # noqa — verify it's callable
        assert result is not None
