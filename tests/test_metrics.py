"""Tests for quant_lib.performance.metrics — performance calculation."""

import math

import numpy as np
import pandas as pd
import pytest

from quant_lib.performance.metrics import compute_metrics


@pytest.fixture
def nav_series():
    """A steadily increasing NAV over ~1 year with 252 daily points."""
    dates = pd.date_range("2024-01-01", periods=252, freq="B")
    # Start at 1.0, grow to ~1.20 (20% return over 1 year)
    daily_return = 0.20 / 252
    nav = 1.0 * (1 + daily_return) ** np.arange(252)
    return pd.Series(nav, index=dates)


@pytest.fixture
def flat_nav():
    """Constant NAV (zero return, zero volatility)."""
    dates = pd.date_range("2024-01-01", periods=252, freq="B")
    return pd.Series(1.0, index=dates)


@pytest.fixture
def declining_nav():
    """Steadily declining NAV."""
    dates = pd.date_range("2024-01-01", periods=252, freq="B")
    daily_decline = -0.20 / 252
    nav = 1.0 * (1 + daily_decline) ** np.arange(252)
    return pd.Series(nav, index=dates)


class TestComputeMetrics:
    def test_returns_dict_with_expected_keys(self, nav_series):
        result = compute_metrics(nav_series)
        for key in ["total_return", "cagr", "annualized_volatility",
                     "sharpe_ratio", "max_drawdown"]:
            assert key in result

    def test_total_return_positive_for_growth(self, nav_series):
        result = compute_metrics(nav_series)
        assert result["total_return"] > 0.0

    def test_cagr_approximately_matches_annual_growth(self, nav_series):
        result = compute_metrics(nav_series)
        # Daily compounding: (1 + 0.20/252)^252 - 1 ≈ 0.221
        expected_cagr = (1 + 0.20 / 252) ** 252 - 1
        assert math.isclose(result["cagr"], expected_cagr, abs_tol=0.01)

    def test_sharpe_ratio_is_high_for_steady_growth(self, nav_series):
        result = compute_metrics(nav_series)
        assert result["sharpe_ratio"] > 1.0

    def test_max_drawdown_near_zero_for_steady_growth(self, nav_series):
        result = compute_metrics(nav_series)
        assert result["max_drawdown"] < 0.05

    def test_total_return_zero_for_flat(self, flat_nav):
        result = compute_metrics(flat_nav)
        assert math.isclose(result["total_return"], 0.0, abs_tol=0.01)

    def test_cagr_negative_for_decline(self, declining_nav):
        result = compute_metrics(declining_nav)
        assert result["cagr"] < 0.0

    def test_sharpe_is_zero_for_flat_nav(self, flat_nav):
        result = compute_metrics(flat_nav)
        assert math.isclose(result["sharpe_ratio"], 0.0, abs_tol=0.01)


class TestMaxDrawdown:
    def test_no_drawdown_without_decline(self, flat_nav):
        result = compute_metrics(flat_nav)
        assert result["max_drawdown"] == 0.0

    def test_drawdown_detects_v_shaped_decline(self):
        """Create a V-shaped NAV to test max drawdown detection."""
        dates = pd.date_range("2024-01-01", periods=100, freq="B")
        nav = pd.Series(1.0, index=dates)
        nav.iloc[20:40] = np.linspace(1.0, 0.70, 20)  # decline to -30%
        nav.iloc[40:60] = np.linspace(0.70, 1.0, 20)   # recover
        result = compute_metrics(nav)
        assert result["max_drawdown"] <= -0.29
