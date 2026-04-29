import numpy as np
import pandas as pd


def compute_metrics(
    nav_series: pd.Series,
    risk_free_rate: float = 0.03,
    periods_per_year: int = 252,
) -> dict:
    if nav_series.empty or len(nav_series) < 2:
        return {
            "total_return": 0.0,
            "cagr": 0.0,
            "annualized_volatility": 0.0,
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
        }

    nav = nav_series.values
    start_val = nav[0]
    end_val = nav[-1]

    total_return = (end_val / start_val) - 1

    daily_returns = np.diff(nav) / nav[:-1]
    years = len(daily_returns) / periods_per_year

    if years > 0 and start_val > 0:
        cagr = (end_val / start_val) ** (1 / years) - 1
    else:
        cagr = 0.0

    ann_vol = float(np.std(daily_returns, ddof=1) * np.sqrt(periods_per_year))

    excess_return = cagr - risk_free_rate
    sharpe = excess_return / ann_vol if ann_vol > 0 else 0.0

    peak = np.maximum.accumulate(nav)
    drawdowns = (nav - peak) / peak
    max_drawdown = float(np.min(drawdowns)) if len(drawdowns) > 0 else 0.0

    return {
        "total_return": float(total_return),
        "cagr": float(cagr),
        "annualized_volatility": ann_vol,
        "sharpe_ratio": float(sharpe),
        "max_drawdown": max_drawdown,
    }
