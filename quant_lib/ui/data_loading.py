"""Data loading functions for UI pages. All dependencies injected for testability."""

import json
import sqlite3

import pandas as pd

from quant_lib.account.schema import CREATE_BACKTEST_HISTORY
from quant_lib.engine.backtest_engine import BacktestEngine
from quant_lib.engine.signal_generator import SignalGenerator


def load_dashboard_data(account) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (nav_df, positions_df, trade_log_df) from an account manager."""
    nav = account.get_nav_history()
    positions = account.get_positions()
    trades = account.get_trade_log()
    return nav, positions, trades


def load_factor_list(registry) -> list[str]:
    """Return list of available factor names."""
    return registry.discover()


def load_backtest_results(
    data_manager,
    registry,
    executor,
    factor_name: str,
    start_date: str,
    end_date: str,
    db_path: str,
    top_n: int = 10,
    initial_capital: float = 1_000_000.0,
) -> tuple[dict, pd.Series, pd.DataFrame]:
    """Run a backtest and return (metrics, nav_series, trade_log)."""
    engine = BacktestEngine(
        data_manager=data_manager,
        registry=registry,
        executor=executor,
        db_path=db_path,
    )
    try:
        result = engine.run(
            factor_name=factor_name,
            start_date=start_date,
            end_date=end_date,
            top_n=top_n,
            initial_capital=initial_capital,
        )
    except Exception:
        return {
            "total_return": 0.0,
            "cagr": 0.0,
            "annualized_volatility": 0.0,
            "sharpe_ratio": 0.0,
            "max_drawdown": 0.0,
        }, pd.Series(dtype=float), pd.DataFrame()
    return result["metrics"], result["nav_series"], result["trade_log"]


def load_signal_data(
    data_manager,
    registry,
    executor,
    date: str,
    factor_name: str,
    top_n: int = 10,
) -> pd.DataFrame:
    """Generate next-day signals for a given date."""
    universe = data_manager.get_universe(date)
    if universe.empty:
        return pd.DataFrame()

    # Need some lookback to compute factor values
    factor_values = executor.compute(factor_name, "2020-01-01", date)
    if factor_values.empty:
        return pd.DataFrame()

    sg = SignalGenerator(top_n=top_n)
    positions: list[str] = []
    return sg.generate(
        factor_values=factor_values,
        date=date,
        universe=universe,
        current_positions=positions,
    )


def save_backtest_history(
    db_path: str,
    factor_name: str,
    start_date: str,
    end_date: str,
    top_n: int,
    metrics: dict,
    trade_count: int,
) -> None:
    con = sqlite3.connect(db_path)
    con.execute(CREATE_BACKTEST_HISTORY)
    con.execute(
        "INSERT INTO backtest_history (factor_name, start_date, end_date, top_n, metrics, trade_count) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [factor_name, start_date, end_date, top_n, json.dumps(metrics), trade_count],
    )
    con.commit()
    con.close()
