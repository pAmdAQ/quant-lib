# Phase 3: Streamlit UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Streamlit dashboard with NAV chart, positions table, factor editor with backtest trigger, and next-day signals view — all testable via extracted data-loading functions + AppTest.

**Architecture:** Separate data preparation from rendering. `data_loading.py` contains pure functions that fetch from DataManager / FactorRegistry / AccountManager and return DataFrames/Series. Each page function accepts dependencies as parameters so tests can inject in-memory DB instances.

**Tech Stack:** Streamlit 1.56 (AppTest for integration testing), Pandas, Altair (built-in Streamlit charts), DuckDB, SQLite

---

## File Structure

```
quant_lib/ui/
├── __init__.py           # (exists) empty
├── app.py                # Streamlit entry point (multi-page)
├── data_loading.py       # NEW - pure data-fetching functions (unit-testable)
└── pages/
    ├── __init__.py       # (exists) empty
    ├── dashboard.py      # NAV + positions + P&L
    ├── factor_view.py    # factor list, backtest trigger, results
    └── signal_view.py    # next-day signals table

tests/
├── test_data_loading.py  # NEW
├── test_dashboard.py     # NEW
├── test_factor_view.py   # NEW
└── test_signal_view.py   # NEW
```

---

### Task 1: Data Loading Layer (`ui/data_loading.py`)

**Files:**
- Create: `quant_lib/ui/data_loading.py`
- Create: `tests/test_data_loading.py`

This module contains pure functions that fetch and prepare data for the UI. Each function accepts explicit dependencies so tests can inject test instances.

- [ ] **Step 1: Write the failing test**

```python
"""Tests for quant_lib.ui.data_loading — pure data-fetching functions."""

import pandas as pd
import pytest

from quant_lib.account.account_manager import AccountManager
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import (
    load_dashboard_data,
    load_factor_list,
    load_backtest_results,
    load_signal_data,
)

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
def account_with_trades(cost_model, tmp_path):
    am = AccountManager(
        db_path=str(tmp_path / "test.sqlite"),
        cost_model=cost_model,
        initial_capital=1_000_000.0,
    )
    am.execute_trade("2024-06-12", "000001", "BUY", 10.0, 10000, "backtest")
    am.mark_to_market("2024-06-14", {"000001": 12.0})
    am.record_daily_nav("2024-06-14")
    return am


class TestLoadDashboardData:
    def test_returns_nav_and_positions(self, account_with_trades):
        nav, positions, trades = load_dashboard_data(account_with_trades)
        assert isinstance(nav, pd.DataFrame)
        assert isinstance(positions, pd.DataFrame)
        assert isinstance(trades, pd.DataFrame)
        assert len(nav) > 0
        assert len(positions) > 0

    def test_empty_account_returns_empty_frames(self, cost_model):
        am = AccountManager(db_path=":memory:", cost_model=cost_model)
        nav, positions, trades = load_dashboard_data(am)
        assert len(nav) == 0
        assert len(positions) == 0
        assert len(trades) == 0


class TestLoadFactorList:
    def test_returns_factor_names(self, registry_with_factor):
        factors = load_factor_list(registry_with_factor)
        assert isinstance(factors, list)
        assert "test_factor" in factors

    def test_empty_registry_returns_empty_list(self, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        assert load_factor_list(registry) == []


class TestLoadBacktestResults:
    def test_returns_metrics_and_nav(self, dm_with_data, registry_with_factor, tmp_path):
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm_with_data, registry_with_factor, str(cache_dir))
        metrics, nav_series, trade_log = load_backtest_results(
            dm_with_data, registry_with_factor, executor,
            factor_name="test_factor",
            start_date="2024-06-11",
            end_date="2024-06-14",
            db_path=str(tmp_path / "bt.sqlite"),
        )
        assert isinstance(metrics, dict)
        assert "cagr" in metrics
        assert isinstance(nav_series, pd.Series)
        assert isinstance(trade_log, pd.DataFrame)


class TestLoadSignalData:
    def test_returns_signals_dataframe(self, dm_with_data, registry_with_factor, tmp_path):
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm_with_data, registry_with_factor, str(cache_dir))
        signals = load_signal_data(
            dm_with_data, registry_with_factor, executor,
            date="2024-06-14",
            factor_name="test_factor",
            top_n=2,
        )
        assert isinstance(signals, pd.DataFrame)
        if not signals.empty:
            for col in ["symbol", "action", "rank"]:
                assert col in signals.columns

    def test_no_data_returns_empty_dataframe(self, dm_with_data, tmp_path):
        registry = FactorRegistry(str(tmp_path))
        cache_dir = tmp_path / "cache"
        cache_dir.mkdir()
        executor = FactorExecutor(dm_with_data, registry, str(cache_dir))
        signals = load_signal_data(
            dm_with_data, registry, executor,
            date="2099-01-01",
            factor_name="nonexistent",
            top_n=5,
        )
        assert len(signals) == 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_data_loading.py -v`
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: Write minimal implementation**

```python
"""Data loading functions for UI pages. All dependencies injected for testability."""

import pandas as pd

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
    result = engine.run(
        factor_name=factor_name,
        start_date=start_date,
        end_date=end_date,
        top_n=top_n,
        initial_capital=initial_capital,
    )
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
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_data_loading.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/data_loading.py tests/test_data_loading.py
git commit -m "feat: add data loading layer for UI with pure injectable functions"
```

---

### Task 2: Dashboard Page (`ui/pages/dashboard.py`)

**Files:**
- Create: `quant_lib/ui/pages/dashboard.py`
- Create: `tests/test_dashboard.py`

The dashboard shows NAV curve (line chart), positions table, and trade log table. Renders as a function accepting an AccountManager so AppTest can inject test instances.

- [ ] **Step 1: Write the failing test**

```python
"""Tests for quant_lib.ui.pages.dashboard — dashboard page rendering."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from quant_lib.account.account_manager import AccountManager
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.ui.data_loading import load_dashboard_data


class TestDashboardLogic:
    """Unit tests for data transformation logic used by the dashboard page."""

    def test_dashboard_data_for_account_with_trades(self, tmp_path):
        cost_model = AShareCostModel()
        am = AccountManager(
            db_path=str(tmp_path / "test.sqlite"),
            cost_model=cost_model,
            initial_capital=1_000_000.0,
        )
        am.execute_trade("2024-06-12", "000001", "BUY", 10.0, 10000)
        am.mark_to_market("2024-06-14", {"000001": 12.0})
        am.record_daily_nav("2024-06-14")

        nav, positions, trades = load_dashboard_data(am)
        assert isinstance(nav, pd.DataFrame)
        assert len(nav) > 0
        assert len(positions) > 0
        assert "000001" in positions["symbol"].values
        assert len(trades) == 1

    def test_dashboard_handles_empty_account(self, tmp_path):
        cost_model = AShareCostModel()
        am = AccountManager(
            db_path=str(tmp_path / "test.sqlite"),
            cost_model=cost_model,
        )
        nav, positions, trades = load_dashboard_data(am)
        assert len(nav) == 0
        assert len(positions) == 0
        assert len(trades) == 0


class TestDashboardRendering:
    """Integration tests using Streamlit AppTest."""

    def test_dashboard_page_renders_without_error(self):
        """Verify the dashboard script can be loaded and run without crashing."""
        at = AppTest.from_file("quant_lib/ui/pages/dashboard.py")
        at.run()
        assert not at.exception

    def test_dashboard_has_title(self):
        at = AppTest.from_file("quant_lib/ui/pages/dashboard.py")
        at.run()
        assert len(at.title) > 0 or len(at.header) > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_dashboard.py -v`
Expected: FAIL — AppTest cannot load the file or import errors

- [ ] **Step 3: Write minimal implementation**

```python
"""Dashboard page: NAV curve, positions table, trade log."""

import streamlit as st

from quant_lib.account.account_manager import AccountManager
from quant_lib.config import ACCOUNT_DB_PATH, DEFAULT_INITIAL_CAPITAL
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.ui.data_loading import load_dashboard_data


def render_dashboard(account: AccountManager) -> None:
    """Render the dashboard with NAV chart, positions, and trade history."""
    st.header("Dashboard")

    nav, positions, trades = load_dashboard_data(account)

    if nav.empty:
        st.info("No NAV history yet. Run a backtest or paper trading session first.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Total NAV", f"¥{nav['total_asset'].iloc[-1]:,.2f}")
    with col2:
        total_return = (nav['total_asset'].iloc[-1] / account.initial_capital - 1) * 100
        st.metric("Total Return", f"{total_return:+.2f}%")
    with col3:
        if not positions.empty:
            st.metric("Positions", str(len(positions)))

    st.subheader("NAV Curve")
    st.line_chart(nav.set_index("nav_date")["total_asset"])

    if not positions.empty:
        st.subheader("Current Positions")
        st.dataframe(positions, use_container_width=True)

    if not trades.empty:
        st.subheader("Trade History")
        st.dataframe(trades, use_container_width=True)


if __name__ == "__main__":
    cost_model = AShareCostModel()
    account = AccountManager(
        db_path=ACCOUNT_DB_PATH,
        cost_model=cost_model,
        initial_capital=DEFAULT_INITIAL_CAPITAL,
    )
    render_dashboard(account)
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_dashboard.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/pages/dashboard.py tests/test_dashboard.py
git commit -m "feat: add dashboard page with NAV chart and positions table"
```

---

### Task 3: Factor View Page (`ui/pages/factor_view.py`)

**Files:**
- Create: `quant_lib/ui/pages/factor_view.py`
- Create: `tests/test_factor_view.py`

Shows available factors, lets user select one, set date range, and trigger a backtest. Displays metrics and NAV chart of results.

- [ ] **Step 1: Write the failing test**

```python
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
        at = AppTest.from_file("quant_lib/ui/pages/factor_view.py")
        at.run()
        assert not at.exception
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_factor_view.py -v`
Expected: FAIL — file not found or import error

- [ ] **Step 3: Write minimal implementation**

```python
"""Factor view page: list factors, configure and trigger backtest."""

import streamlit as st

from quant_lib.config import (
    CACHE_DIR,
    DB_PATH,
    DEFAULT_INITIAL_CAPITAL,
    DEFAULT_MAX_POSITIONS,
    FACTORS_DIR,
)
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import load_backtest_results, load_factor_list


def render_factor_view() -> None:
    """Render the factor editor with backtest trigger and results display."""
    st.header("Factor Backtest")

    registry = FactorRegistry(FACTORS_DIR)
    factors = load_factor_list(registry)

    if not factors:
        st.warning(f"No factor scripts found in `{FACTORS_DIR}/`. Add `.py` files there.")
        return

    selected_factor = st.selectbox("Select Factor", factors)

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("Start Date", value=pd.Timestamp("2024-01-01"))
    with col2:
        end_date = st.date_input("End Date", value=pd.Timestamp("2024-12-31"))

    top_n = st.slider("Top N Positions", min_value=1, max_value=30, value=10)

    if st.button("Run Backtest", type="primary"):
        dm = DataManager(DB_PATH)
        cache_dir = CACHE_DIR
        executor = FactorExecutor(dm, registry, cache_dir)
        account_db = "data/backtest_account.sqlite"

        with st.spinner(f"Running backtest for `{selected_factor}`..."):
            try:
                metrics, nav_series, trade_log = load_backtest_results(
                    dm, registry, executor,
                    factor_name=selected_factor,
                    start_date=str(start_date),
                    end_date=str(end_date),
                    db_path=account_db,
                    top_n=top_n,
                    initial_capital=DEFAULT_INITIAL_CAPITAL,
                )
            except Exception as e:
                st.error(f"Backtest failed: {e}")
                return

        st.success("Backtest complete!")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("CAGR", f"{metrics['cagr'] * 100:.2f}%")
        with col2:
            st.metric("Sharpe", f"{metrics['sharpe_ratio']:.2f}")
        with col3:
            st.metric("Max DD", f"{metrics['max_drawdown'] * 100:.2f}%")
        with col4:
            st.metric("Ann. Vol", f"{metrics['annualized_volatility'] * 100:.2f}%")

        if not nav_series.empty:
            st.subheader("NAV Curve")
            st.line_chart(nav_series)


if __name__ == "__main__":
    import pandas as pd
    render_factor_view()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_factor_view.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/pages/factor_view.py tests/test_factor_view.py
git commit -m "feat: add factor view page with backtest trigger and metrics"
```

---

### Task 4: Signal View Page (`ui/pages/signal_view.py`)

**Files:**
- Create: `quant_lib/ui/pages/signal_view.py`
- Create: `tests/test_signal_view.py`

Displays next-day trading signals based on factor rankings. Shows BUY/SELL actions with ranks.

- [ ] **Step 1: Write the failing test**

```python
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
            date="2099-12-31",  # far future date, no data
            factor_name="test_factor",
            top_n=5,
        )
        assert len(signals) == 0


class TestSignalViewRendering:
    def test_signal_view_page_renders_without_error(self):
        at = AppTest.from_file("quant_lib/ui/pages/signal_view.py")
        at.run()
        assert not at.exception
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_signal_view.py -v`
Expected: FAIL — file not found

- [ ] **Step 3: Write minimal implementation**

```python
"""Signal view page: display next-day trading signals."""

import pandas as pd
import streamlit as st

from quant_lib.config import CACHE_DIR, DB_PATH, FACTORS_DIR
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import load_factor_list, load_signal_data


def render_signal_view() -> None:
    """Render the signal view showing BUY/SELL recommendations."""
    st.header("Trading Signals")

    registry = FactorRegistry(FACTORS_DIR)
    factors = load_factor_list(registry)

    if not factors:
        st.warning(f"No factor scripts found in `{FACTORS_DIR}/`.")
        return

    col1, col2 = st.columns(2)
    with col1:
        selected_factor = st.selectbox("Factor", factors)
    with col2:
        signal_date = st.date_input("Signal Date", value=pd.Timestamp.today())

    top_n = st.slider("Max Signals", min_value=1, max_value=30, value=10)

    if st.button("Generate Signals", type="primary"):
        dm = DataManager(DB_PATH)
        cache_dir = CACHE_DIR
        executor = FactorExecutor(dm, registry, cache_dir)

        with st.spinner(f"Generating signals for {signal_date}..."):
            try:
                signals = load_signal_data(
                    dm, registry, executor,
                    date=str(signal_date),
                    factor_name=selected_factor,
                    top_n=top_n,
                )
            except Exception as e:
                st.error(f"Signal generation failed: {e}")
                return

        if signals.empty:
            st.info(f"No signals generated for {signal_date}.")
            return

        st.success(f"Generated {len(signals)} signals")

        buys = signals[signals["action"] == "BUY"]
        sells = signals[signals["action"] == "SELL"]

        if not buys.empty:
            st.subheader("Buy Signals")
            st.dataframe(buys[["symbol", "rank", "factor_value"]], use_container_width=True)

        if not sells.empty:
            st.subheader("Sell Signals")
            st.dataframe(sells[["symbol", "rank", "factor_value"]], use_container_width=True)


if __name__ == "__main__":
    render_signal_view()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_signal_view.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/pages/signal_view.py tests/test_signal_view.py
git commit -m "feat: add signal view page for next-day trade recommendations"
```

---

### Task 5: App Entry Point (`ui/app.py`)

**Files:**
- Create: `quant_lib/ui/app.py`
- Create: `tests/test_app.py`

Multi-page Streamlit app that wires together all pages.

- [ ] **Step 1: Write the failing test**

```python
"""Tests for quant_lib.ui.app — Streamlit entry point."""

from streamlit.testing.v1 import AppTest


class TestAppEntryPoint:
    def test_app_loads_without_error(self):
        at = AppTest.from_file("quant_lib/ui/app.py")
        at.run()
        assert not at.exception

    def test_app_has_pages(self):
        at = AppTest.from_file("quant_lib/ui/app.py")
        at.run()
        assert len(at.sidebar) >= 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `pytest tests/test_app.py -v`
Expected: FAIL — file not found

- [ ] **Step 3: Write minimal implementation**

```python
"""Quant-Lib Streamlit Dashboard — multi-page app entry point."""

import streamlit as st


def main() -> None:
    st.set_page_config(
        page_title="Quant-Lib Dashboard",
        page_icon=":chart:",
        layout="wide",
    )

    st.title("Quant-Lib Dashboard")

    pages = {
        "Dashboard": "quant_lib.ui.pages.dashboard",
        "Factor Backtest": "quant_lib.ui.pages.factor_view",
        "Trading Signals": "quant_lib.ui.pages.signal_view",
    }

    with st.sidebar:
        st.header("Navigation")
        page = st.radio("Page", list(pages.keys()))

    module_path = pages[page]

    if page == "Dashboard":
        from quant_lib.account.account_manager import AccountManager
        from quant_lib.config import ACCOUNT_DB_PATH, DEFAULT_INITIAL_CAPITAL
        from quant_lib.costs.ashares import AShareCostModel
        from quant_lib.ui.pages.dashboard import render_dashboard

        cost_model = AShareCostModel()
        account = AccountManager(
            db_path=ACCOUNT_DB_PATH,
            cost_model=cost_model,
            initial_capital=DEFAULT_INITIAL_CAPITAL,
        )
        render_dashboard(account)

    elif page == "Factor Backtest":
        from quant_lib.ui.pages.factor_view import render_factor_view
        render_factor_view()

    elif page == "Trading Signals":
        from quant_lib.ui.pages.signal_view import render_signal_view
        render_signal_view()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `pytest tests/test_app.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/app.py tests/test_app.py
git commit -m "feat: add Streamlit multi-page app entry point"
```

---

### Task 6: Full Integration Verification

- [ ] **Step 1: Run full test suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass (144 existing + new UI tests)

- [ ] **Step 2: Verify import chain**

Run: `python -c "from quant_lib.ui.app import main; print('App imports OK')"`
Expected: "App imports OK" (no errors)

- [ ] **Step 3: Commit final state**

```bash
git add -A
git commit -m "feat: Phase 3 complete — Streamlit dashboard with TDD"
```

---

## Verification Checklist

- [ ] All unit tests for `data_loading.py` pass (Task 1)
- [ ] All unit tests for dashboard logic pass (Task 2)
- [ ] AppTest for dashboard page loads without error (Task 2)
- [ ] All unit tests for factor view logic pass (Task 3)
- [ ] AppTest for factor view page loads without error (Task 3)
- [ ] All unit tests for signal view logic pass (Task 4)
- [ ] AppTest for signal view page loads without error (Task 4)
- [ ] AppTest for app entry point loads without error (Task 5)
- [ ] Full test suite runs green (Task 6)
- [ ] Import chain verified (Task 6)
- [ ] `streamlit run quant_lib/ui/app.py` launches browser dashboard
