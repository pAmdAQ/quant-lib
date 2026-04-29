"""Example momentum factor: 20-day price return."""

import pandas as pd


def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df["close"].groupby("symbol").pct_change(20)
