"""Shared fixtures for quant_lib tests."""

import pandas as pd
import pytest

from quant_lib.costs.ashares import AShareCostModel


@pytest.fixture
def cost_model():
    return AShareCostModel()


@pytest.fixture
def sample_date() -> str:
    return "2024-06-15"


@pytest.fixture
def sample_bars_df():
    """Small synthetic dataset: 3 stocks x 5 days."""
    dates = pd.to_datetime(["2024-06-10", "2024-06-11", "2024-06-12", "2024-06-13", "2024-06-14"])
    symbols = ["000001", "000002", "000003"]
    rows = []
    for sym in symbols:
        base_price = {"000001": 10.0, "000002": 20.0, "000003": 50.0}[sym]
        for i, d in enumerate(dates):
            rows.append({
                "trade_date": d,
                "symbol": sym,
                "symbol_name": f"stock_{sym}",
                "open": base_price + i * 0.1,
                "high": base_price + i * 0.2,
                "low": base_price + i * 0.05,
                "close": base_price + i * 0.15,
                "volume": 1_000_000 + i * 100_000,
                "amount": (base_price + i * 0.15) * (1_000_000 + i * 100_000),
                "adj_close": base_price + i * 0.15,
                "prev_close": base_price + (i - 1) * 0.15 if i > 0 else base_price,
                "change_pct": 1.5,
                "adj_factor": 1.0,
                "is_st": False,
                "is_suspended": sym == "000003" and i == 4,
                "is_limit_up": False,
                "is_limit_down": False,
            })
    return pd.DataFrame(rows)
