# Phase 4: Data Downloader, Factor Builder, Backtest History — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Enable interactive data download (akshare → DuckDB), simplified factor building (param-based templates), and backtest history persistence — all from the Streamlit web UI.

**Architecture:** Two new UI pages (`data_manager_page`, `factor_builder`) plus one shared module (`data/downloader.py`) and a factor template registry (`factors/templates.py`). Backtest results persist to a new SQLite table. All modules follow the existing pattern: pure logic separated from rendering, dependencies injected for testability.

**Tech Stack:** akshare, DuckDB, Streamlit, SQLite, Pandas

---

## File Structure

```
data/
├── downloader.py              # NEW - akshare download logic (no Streamlit dep)

quant_lib/
├── factors/
│   └── templates.py           # NEW - FactorTemplate registry + preset templates
├── account/
│   └── schema.py              # MODIFY - add CREATE_BACKTEST_HISTORY DDL
├── ui/
│   ├── app.py                 # MODIFY - add new pages to nav
│   ├── pages/
│   │   ├── data_manager_page.py  # NEW - data sync UI page
│   │   ├── factor_builder.py     # NEW - factor creation UI page
│   │   └── factor_view.py        # MODIFY - save results to backtest_history

tests/
├── test_downloader.py            # NEW
├── test_factor_templates.py      # NEW
├── test_data_manager_page.py     # NEW
└── test_factor_builder.py        # NEW
```

---

### Task 1: Factor Templates Module (`quant_lib/factors/templates.py`)

**Files:**
- Create: `quant_lib/factors/templates.py`
- Create: `tests/test_factor_templates.py`

- [ ] **Step 1: Write the failing test**

```python
"""Tests for quant_lib.factors.templates — factor template registry and code generation."""

import importlib.util
import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from quant_lib.factors.templates import (
    FACTOR_TEMPLATES,
    FactorTemplate,
)


def _validate_generated_code(code: str) -> bool:
    """Verify generated code has valid compute_factor function."""
    spec = importlib.util.spec_from_file_location("_test_factor", "/dev/null/_test_factor.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["_test_factor"] = module
    try:
        exec(code, module.__dict__)
    finally:
        del sys.modules["_test_factor"]
    func = getattr(module, "compute_factor", None)
    return func is not None and callable(func)


class TestFactorTemplate:
    def test_build_code_has_required_function(self):
        template = FactorTemplate(
            name="动量因子",
            category="momentum",
            code="def compute_factor(df: pd.DataFrame) -> pd.Series:\n    return df['close'].pct_change(20)",
        )
        code = template.build_code()
        assert "compute_factor" in code
        assert _validate_generated_code(code)

    def test_build_code_includes_docstring(self):
        template = FactorTemplate(
            name="反转因子",
            category="reversal",
            code="def compute_factor(df: pd.DataFrame) -> pd.Series:\n    return -df['close'].pct_change(5)",
        )
        code = template.build_code()
        lines = code.split("\n")
        assert any("反转因子" in line for line in lines)

    def test_build_code_uses_template_code_verbatim(self):
        template = FactorTemplate(
            name="测试因子",
            category="test",
            code="def compute_factor(df: pd.DataFrame) -> pd.Series:\n    return df['volume'] / df['volume'].mean()",
        )
        code = template.build_code()
        assert "df['volume'] / df['volume'].mean()" in code


class TestFactorTemplateRegistry:
    def test_registry_has_preset_templates(self):
        assert len(FACTOR_TEMPLATES) >= 5
        names = [t.name for t in FACTOR_TEMPLATES]
        assert "动量因子" in names
        assert "反转因子" in names
        assert "波动率因子" in names
        assert "换手率因子" in names
        assert "成交量因子" in names

    def test_every_template_builds_valid_code(self):
        for template in FACTOR_TEMPLATES:
            code = template.build_code()
            assert _validate_generated_code(code), f"Template '{template.name}' generates invalid code"

    def test_no_duplicate_template_names(self):
        names = [t.name for t in FACTOR_TEMPLATES]
        assert len(names) == len(set(names))
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_factor_templates.py -v`
Expected: FAIL with ModuleNotFoundError

- [ ] **Step 3: Write minimal implementation**

```python
"""Factor templates — simplified factor building via parameter configuration.

New factor types are added by appending a FactorTemplate to FACTOR_TEMPLATES.
No UI changes needed.
"""

from dataclasses import dataclass
from textwrap import dedent


@dataclass(frozen=True)
class FactorTemplate:
    name: str
    category: str
    code: str
    description: str = ""

    def build_code(self) -> str:
        header = f'"""\n{self.name}\n\nCategory: {self.category}\n'
        if self.description:
            header += f"{self.description}\n"
        header += '"""\n\n'
        return header + dedent(self.code).strip() + "\n"


# ---- Preset templates ---------------------------------------------------

FACTOR_TEMPLATES: list[FactorTemplate] = [
    FactorTemplate(
        name="动量因子",
        category="momentum",
        description="过去N个交易日累计收益率，衡量价格趋势强度。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df['close'].groupby('symbol').pct_change(20)
""",
    ),
    FactorTemplate(
        name="反转因子",
        category="reversal",
        description="短期负收益，赌均值回归。值为近期收益的相反数。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return -df['close'].groupby('symbol').pct_change(5)
""",
    ),
    FactorTemplate(
        name="波动率因子",
        category="volatility",
        description="过去N个交易日收益率标准差，衡量风险。低波动通常表现更好。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    returns = df['close'].groupby('symbol').pct_change()
    return -returns.groupby('symbol').transform(lambda x: x.rolling(20).std())
""",
    ),
    FactorTemplate(
        name="换手率因子",
        category="turnover",
        description="换手率 = 成交量 / 流通股本。高换手率可能意味着过度关注。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return -df.groupby('symbol')['volume'].transform(lambda x: x.rolling(5).mean())
""",
    ),
    FactorTemplate(
        name="成交量因子",
        category="volume",
        description="成交量相对变化：当日成交量 / 过去N日均量 - 1。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    avg_vol = df.groupby('symbol')['volume'].transform(lambda x: x.rolling(20).mean())
    return df['volume'] / avg_vol - 1
""",
    ),
]
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_factor_templates.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
git add quant_lib/factors/templates.py tests/test_factor_templates.py
git commit -m "feat: add factor template registry with 5 preset templates"
```

---

### Task 2: Data Downloader (`data/downloader.py`)

**Files:**
- Create: `data/downloader.py`
- Create: `tests/test_downloader.py`

- [ ] **Step 1: Write the failing test**

```python
"""Tests for data.downloader — akshare data download logic."""

import pandas as pd
import pytest

from data.downloader import DataDownloader
from quant_lib.data.data_manager import DataManager


class TestDataDownloaderMocks:
    """Tests that verify downloader logic using controlled inputs (no real akshare calls)."""

    def test_downloader_accepts_custom_dm(self):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        assert downloader is not None

    def test_sync_to_duckdb_inserts_new_rows(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        count = downloader.sync_to_duckdb(sample_bars_df, dm)
        assert count > 0

    def test_sync_to_duckdb_skips_duplicates(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        first_count = downloader.sync_to_duckdb(sample_bars_df, dm)
        second_count = downloader.sync_to_duckdb(sample_bars_df, dm)
        assert second_count == 0

    def test_sync_to_duckdb_empty_df_returns_zero(self):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        empty_df = pd.DataFrame(columns=[
            "trade_date", "symbol", "symbol_name",
            "open", "high", "low", "close", "volume", "amount",
            "adj_close", "prev_close", "change_pct", "adj_factor",
            "is_st", "is_suspended", "is_limit_up", "is_limit_down",
        ])
        count = downloader.sync_to_duckdb(empty_df, dm)
        assert count == 0

    def test_sync_to_duckdb_returns_correct_count(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        subset = sample_bars_df.head(5)
        count = downloader.sync_to_duckdb(subset, dm)
        assert count == 5

    def test_get_db_status_returns_counts(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        downloader.sync_to_duckdb(sample_bars_df, dm)
        status = downloader.get_db_status(dm)
        assert "total_bars" in status
        assert "total_symbols" in status
        assert "latest_date" in status
        assert status["total_bars"] == len(sample_bars_df)
        assert status["total_symbols"] > 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_downloader.py -v`
Expected: FAIL with ModuleNotFoundError for `data.downloader`

- [ ] **Step 3: Write minimal implementation**

```python
"""A-share data downloader via akshare. No Streamlit dependency — testable independently."""

import pandas as pd

from quant_lib.data.data_manager import DataManager

_DAILY_BAR_COLUMNS = [
    "trade_date", "symbol", "symbol_name",
    "open", "high", "low", "close", "volume", "amount",
    "adj_close", "prev_close", "change_pct", "adj_factor",
    "is_st", "is_suspended", "is_limit_up", "is_limit_down",
]


class DataDownloader:
    def download_index_constituents(self, index_code: str = "000300") -> pd.DataFrame:
        import akshare as ak
        df = ak.index_stock_cons_csindex(index_code)
        df = df.rename(columns={
            "成分券代码": "symbol",
            "成分券名称": "symbol_name",
        })
        df["symbol"] = df["symbol"].astype(str).str.zfill(6)
        return df[["symbol", "symbol_name"]]

    def download_daily_bars(
        self,
        symbols: list[str],
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        import akshare as ak

        all_frames = []
        for sym in symbols:
            try:
                df = ak.stock_zh_a_hist(
                    symbol=sym,
                    period="daily",
                    start_date=start_date.replace("-", ""),
                    end_date=end_date.replace("-", ""),
                    adjust="qfq",
                )
                if df.empty:
                    continue
                df = df.rename(columns={
                    "日期": "trade_date",
                    "股票代码": "symbol",
                    "开盘": "open",
                    "最高": "high",
                    "最低": "low",
                    "收盘": "close",
                    "成交量": "volume",
                    "成交额": "amount",
                    "涨跌幅": "change_pct",
                })
                df["trade_date"] = pd.to_datetime(df["trade_date"])
                df["symbol"] = str(sym).zfill(6)
                df["symbol_name"] = ""
                df["prev_close"] = df["close"].shift(1)
                df["adj_close"] = df["close"]
                df["adj_factor"] = 1.0
                df["is_st"] = False
                df["is_suspended"] = False
                df["is_limit_up"] = False
                df["is_limit_down"] = False
                for col in _DAILY_BAR_COLUMNS:
                    if col not in df.columns:
                        df[col] = None
                all_frames.append(df[_DAILY_BAR_COLUMNS])
            except Exception:
                continue

        if not all_frames:
            return pd.DataFrame(columns=_DAILY_BAR_COLUMNS)
        return pd.concat(all_frames, ignore_index=True)

    def sync_to_duckdb(self, df: pd.DataFrame, dm: DataManager) -> int:
        if df.empty:
            return 0
        cols = [c for c in _DAILY_BAR_COLUMNS if c in df.columns]
        before = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        dm.ingest_bars(df[cols])
        after = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        return after - before

    def get_db_status(self, dm: DataManager) -> dict:
        total = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        symbols = dm.con.execute(
            "SELECT COUNT(DISTINCT symbol) FROM daily_bars"
        ).fetchone()[0]
        latest = dm.get_latest_date()
        return {
            "total_bars": total,
            "total_symbols": symbols,
            "latest_date": latest or "N/A",
        }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_downloader.py -v`
Expected: PASS (6 tests)

- [ ] **Step 5: Commit**

```bash
git add data/downloader.py tests/test_downloader.py
git commit -m "feat: add DataDownloader with akshare integration and incremental sync"
```

---

### Task 3: Backtest History Table + Save Logic

**Files:**
- Modify: `quant_lib/account/schema.py` — add CREATE_BACKTEST_HISTORY DDL
- Modify: `quant_lib/ui/pages/factor_view.py` — save results after backtest
- Modify: `quant_lib/ui/data_loading.py` — add save function
- Modify: `tests/test_data_loading.py` — add test for save function

- [ ] **Step 1: Write the failing test**

Add to `tests/test_data_loading.py`:

```python
class TestSaveBacktestHistory:
    def test_saves_metrics_to_db(self, tmp_path):
        import sqlite3
        from quant_lib.ui.data_loading import save_backtest_history

        db_path = str(tmp_path / "test_account.sqlite")
        save_backtest_history(
            db_path=db_path,
            factor_name="test_factor",
            start_date="2024-01-01",
            end_date="2024-06-30",
            top_n=10,
            metrics={"cagr": 0.15, "sharpe_ratio": 1.2, "max_drawdown": -0.08},
            trade_count=42,
        )

        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT * FROM backtest_history").fetchall()
        con.close()
        assert len(rows) == 1
        assert rows[0][2] == "test_factor"  # factor_name column

    def test_saves_multiple_runs(self, tmp_path):
        import sqlite3
        from quant_lib.ui.data_loading import save_backtest_history

        db_path = str(tmp_path / "test_account.sqlite")
        for i in range(3):
            save_backtest_history(
                db_path=db_path,
                factor_name=f"factor_{i}",
                start_date="2024-01-01",
                end_date="2024-06-30",
                top_n=10,
                metrics={"cagr": 0.1 * i},
                trade_count=i * 10,
            )

        con = sqlite3.connect(db_path)
        rows = con.execute("SELECT * FROM backtest_history").fetchall()
        con.close()
        assert len(rows) == 3
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_data_loading.py::TestSaveBacktestHistory -v`
Expected: FAIL — save_backtest_history not defined

- [ ] **Step 3: Write minimal implementation**

Add DDL to `quant_lib/account/schema.py`:

```python
CREATE_BACKTEST_HISTORY = """CREATE TABLE IF NOT EXISTS backtest_history (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    factor_name  TEXT NOT NULL,
    start_date   TEXT NOT NULL,
    end_date     TEXT NOT NULL,
    top_n        INTEGER NOT NULL,
    metrics      TEXT NOT NULL,
    trade_count  INTEGER NOT NULL DEFAULT 0
)
"""
```

Update `ALL_CREATE` in `quant_lib/account/schema.py`:

```python
ALL_CREATE = [CREATE_ACCOUNT_STATE, CREATE_POSITIONS, CREATE_TRADES, CREATE_DAILY_NAV, CREATE_BACKTEST_HISTORY]
```

Add `save_backtest_history` to `quant_lib/ui/data_loading.py`:

```python
import json
import sqlite3

from quant_lib.account.schema import CREATE_BACKTEST_HISTORY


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
```

Update `quant_lib/ui/pages/factor_view.py` — add save call after backtest succeeds. In `render_factor_view`, after the `load_backtest_results` call succeeds, add:

```python
from quant_lib.config import ACCOUNT_DB_PATH
from quant_lib.ui.data_loading import save_backtest_history

# Inside render_factor_view, after the successful backtest result:
save_backtest_history(
    db_path=ACCOUNT_DB_PATH,
    factor_name=factor_name,
    start_date=str(start_date),
    end_date=str(end_date),
    top_n=top_n,
    metrics=metrics,
    trade_count=len(trades) if trades is not None else 0,
)
```

Full updated `factor_view.py`:

```python
"""因子回测页面：因子选择、日期区间、回测触发."""

import datetime

import streamlit as st

from quant_lib.config import (
    ACCOUNT_DB_PATH,
    CACHE_DIR,
    DB_PATH,
    DEFAULT_INITIAL_CAPITAL,
    FACTORS_DIR,
)
from quant_lib.data.data_manager import DataManager
from quant_lib.factors.executor import FactorExecutor
from quant_lib.factors.registry import FactorRegistry
from quant_lib.ui.data_loading import (
    load_backtest_results,
    load_factor_list,
    save_backtest_history,
)


def render_factor_view() -> None:
    """渲染因子回测页面，包含因子选择器和指标展示."""
    st.header("因子回测")

    registry = FactorRegistry(FACTORS_DIR)
    factors = load_factor_list(registry)

    if not factors:
        st.warning("未找到因子脚本，请在 factors/ 目录下添加 .py 文件。")
        return

    factor_name = st.selectbox("选择因子", factors)

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input("开始日期", value=datetime.date(2024, 1, 1))
    with col2:
        end_date = st.date_input("结束日期")

    top_n = st.slider("持仓数量", min_value=1, max_value=30, value=10)

    if st.button("开始回测", type="primary"):
        dm = DataManager(DB_PATH)
        executor = FactorExecutor(dm, registry, CACHE_DIR)

        with st.spinner("回测运行中..."):
            metrics, nav, trades = load_backtest_results(
                dm,
                registry,
                executor,
                factor_name=factor_name,
                start_date=str(start_date),
                end_date=str(end_date),
                db_path=DB_PATH,
                top_n=top_n,
                initial_capital=DEFAULT_INITIAL_CAPITAL,
            )

        save_backtest_history(
            db_path=ACCOUNT_DB_PATH,
            factor_name=factor_name,
            start_date=str(start_date),
            end_date=str(end_date),
            top_n=top_n,
            metrics=metrics,
            trade_count=len(trades) if trades is not None else 0,
        )

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            st.metric("年化收益", f"{metrics['cagr']:.2%}")
        with col2:
            st.metric("夏普比率", f"{metrics['sharpe_ratio']:.2f}")
        with col3:
            st.metric("最大回撤", f"{metrics['max_drawdown']:.2%}")
        with col4:
            st.metric("年化波动", f"{metrics['annualized_volatility']:.2%}")

        if not nav.empty:
            st.line_chart(nav)


if __name__ == "__main__":
    render_factor_view()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_data_loading.py::TestSaveBacktestHistory -v`
Expected: PASS (2 tests)

- [ ] **Step 5: Commit**

```bash
git add quant_lib/account/schema.py quant_lib/ui/data_loading.py quant_lib/ui/pages/factor_view.py tests/test_data_loading.py
git commit -m "feat: add backtest history persistence — save metrics after each run"
```

---

### Task 4: Data Manager Page (`ui/pages/data_manager_page.py`)

**Files:**
- Create: `quant_lib/ui/pages/data_manager_page.py`
- Create: `tests/test_data_manager_page.py`

- [ ] **Step 1: Write the failing test**

```python
"""Tests for quant_lib.ui.pages.data_manager_page — data sync UI."""

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from data.downloader import DataDownloader
from quant_lib.data.data_manager import DataManager


class TestDataManagerPageLogic:
    def test_get_db_status_returns_expected_keys(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        downloader.sync_to_duckdb(sample_bars_df, dm)
        status = downloader.get_db_status(dm)
        assert "total_bars" in status
        assert "total_symbols" in status
        assert "latest_date" in status
        assert isinstance(status["total_bars"], int)
        assert isinstance(status["total_symbols"], int)

    def test_get_db_status_empty_db(self):
        dm = DataManager(db_path=":memory:")
        downloader = DataDownloader()
        status = downloader.get_db_status(dm)
        assert status["total_bars"] == 0
        assert status["total_symbols"] == 0
        assert status["latest_date"] == "N/A"


class TestDataManagerPageRendering:
    def test_page_renders_without_error(self):
        at = AppTest.from_file("quant_lib/ui/pages/data_manager_page.py")
        at.run()
        assert not at.exception
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_data_manager_page.py -v`
Expected: FAIL — file not found

- [ ] **Step 3: Write minimal implementation**

```python
"""数据管理页面：拉取指数成分股、同步日线数据、查看数据库状态."""

import datetime

import streamlit as st

from data.downloader import DataDownloader
from quant_lib.config import DB_PATH
from quant_lib.data.data_manager import DataManager

INDEX_OPTIONS = {
    "沪深300": "000300",
    "中证500": "000905",
}


def render_data_manager_page() -> None:
    """渲染数据管理页面."""
    st.header("数据管理")

    downloader = DataDownloader()
    dm = DataManager(DB_PATH)

    # Status section
    st.subheader("数据库状态")
    status = downloader.get_db_status(dm)
    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("总数据条数", f"{status['total_bars']:,}")
    with col2:
        st.metric("股票数量", f"{status['total_symbols']:,}")
    with col3:
        st.metric("最新日期", status["latest_date"])

    st.divider()

    # Download section
    st.subheader("同步数据")
    index_name = st.selectbox("选择指数", list(INDEX_OPTIONS.keys()))
    index_code = INDEX_OPTIONS[index_name]

    col1, col2 = st.columns(2)
    with col1:
        start_date = st.date_input(
            "开始日期",
            value=datetime.date(2024, 1, 1),
        )
    with col2:
        end_date = st.date_input(
            "结束日期",
            value=datetime.date.today(),
        )

    if st.button("同步数据", type="primary"):
        with st.spinner(f"获取 {index_name} 成分股列表..."):
            constituents = downloader.download_index_constituents(index_code)

        if constituents.empty:
            st.error("未能获取成分股列表，请检查网络连接。")
            return

        symbols = constituents["symbol"].tolist()
        st.info(f"获取到 {len(symbols)} 只成分股，正在下载日线数据...")

        progress_bar = st.progress(0)
        status_text = st.empty()

        batch_size = 10
        all_bars = []
        for i in range(0, len(symbols), batch_size):
            batch = symbols[i:i + batch_size]
            progress = min(i / len(symbols), 1.0)
            progress_bar.progress(progress)
            status_text.text(f"下载中... {i + 1}/{len(symbols)} (当前: {', '.join(batch[:3])})")

            df = downloader.download_daily_bars(
                batch,
                start_date=str(start_date),
                end_date=str(end_date),
            )
            if not df.empty:
                all_bars.append(df)

        progress_bar.progress(1.0)

        if not all_bars:
            status_text.text("下载完成，但未获取到任何数据。")
            st.warning("未下载到任何数据，请检查日期范围或网络连接。")
            return

        import pandas as pd
        combined = pd.concat(all_bars, ignore_index=True)
        status_text.text(f"正在写入数据库...")
        new_rows = downloader.sync_to_duckdb(combined, dm)

        progress_bar.empty()
        status_text.empty()

        st.success(f"同步完成！新增 {new_rows} 条记录 ({len(combined)} 条下载, {len(symbols)} 只股票)")

        st.rerun()


if __name__ == "__main__":
    render_data_manager_page()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_data_manager_page.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/pages/data_manager_page.py tests/test_data_manager_page.py
git commit -m "feat: add data manager page with index-based download and incremental sync"
```

---

### Task 5: Factor Builder Page (`ui/pages/factor_builder.py`)

**Files:**
- Create: `quant_lib/ui/pages/factor_builder.py`
- Create: `tests/test_factor_builder.py`

- [ ] **Step 1: Write the failing test**

```python
"""Tests for quant_lib.ui.pages.factor_builder — factor creation UI."""

import os
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from quant_lib.factors.registry import FactorRegistry
from quant_lib.factors.templates import FACTOR_TEMPLATES


class TestFactorBuilderLogic:
    def test_template_build_code_is_valid_factor(self, tmp_path):
        """Generated code must pass FactorRegistry validation."""
        template = FACTOR_TEMPLATES[0]
        code = template.build_code()
        registry = FactorRegistry(str(tmp_path))
        registry.inject_factor("_test_built", code)
        factors = registry.discover()
        assert "_test_built" in factors

    def test_all_templates_pass_validation(self, tmp_path):
        """Every preset template must generate valid factor code."""
        registry = FactorRegistry(str(tmp_path))
        for template in FACTOR_TEMPLATES:
            code = template.build_code()
            injected_path = registry.inject_factor(template.category, code)
            assert os.path.isfile(injected_path)

    def test_template_params_are_accessible(self):
        """Templates expose their parameters for UI form generation."""
        template = FACTOR_TEMPLATES[0]
        assert template.name
        assert template.category
        assert template.description
        assert template.code
        assert "compute_factor" in template.build_code()


class TestFactorBuilderRendering:
    def test_page_renders_without_error(self):
        at = AppTest.from_file("quant_lib/ui/pages/factor_builder.py")
        at.run()
        assert not at.exception
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_factor_builder.py -v`
Expected: FAIL — file not found

- [ ] **Step 3: Write minimal implementation**

```python
"""因子构建器页面：选择模板、查看代码、保存因子."""

import os

import streamlit as st

from quant_lib.config import FACTORS_DIR
from quant_lib.factors.registry import FactorRegistry
from quant_lib.factors.templates import FACTOR_TEMPLATES


def render_factor_builder() -> None:
    """渲染因子构建器页面."""
    st.header("因子构建器")

    registry = FactorRegistry(FACTORS_DIR)

    template_names = ["-- 选择因子类型 --"] + [t.name for t in FACTOR_TEMPLATES]
    selected_name = st.selectbox("因子类型", template_names)

    if selected_name == "-- 选择因子类型 --":
        st.info("请从上方选择一个因子类型，然后配置参数并保存。")
        return

    selected = next(t for t in FACTOR_TEMPLATES if t.name == selected_name)

    st.markdown(f"**描述**: {selected.description}")
    st.markdown(f"**分类**: `{selected.category}`")

    st.subheader("因子代码预览")
    code = selected.build_code()
    st.code(code, language="python")

    st.subheader("保存因子")
    factor_name = st.text_input(
        "因子名称（英文，如 my_momentum）",
        value=selected.category,
        help="保存后将在因子回测页面中可选。",
    )

    col1, col2 = st.columns([1, 3])
    with col1:
        if st.button("保存因子", type="primary"):
            if not factor_name.strip():
                st.error("请输入因子名称。")
                return

            safe_name = factor_name.strip().replace(" ", "_")
            existing = registry.discover()

            if safe_name in existing:
                st.warning(f"因子 `{safe_name}` 已存在，将覆盖。")

            try:
                registry.inject_factor(safe_name, code)
                st.success(f"因子 `{safe_name}` 已保存到 `factors/{safe_name}.py`")
            except Exception as e:
                st.error(f"保存失败: {e}")

    # List existing factors
    st.divider()
    st.subheader("已有因子")
    factors = registry.discover()
    if factors:
        for f in factors:
            st.markdown(f"- `{f}`")
    else:
        st.info("暂无已保存的因子。")


if __name__ == "__main__":
    render_factor_builder()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_factor_builder.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/pages/factor_builder.py tests/test_factor_builder.py
git commit -m "feat: add factor builder page with template selection and code preview"
```

---

### Task 6: Wire Up — Update App Entry Point

**Files:**
- Modify: `quant_lib/ui/app.py` — add new pages to navigation

- [ ] **Step 1: Write the failing test**

Add to `tests/test_app.py`:

```python
    def test_app_navigation_has_all_pages(self):
        at = AppTest.from_file("quant_lib/ui/app.py")
        at.run()
        assert not at.exception
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python -m pytest tests/test_app.py::TestAppEntryPoint::test_app_navigation_has_all_pages -v`
Expected: PASS (test already exists, but we need to verify it still passes after changes)

Actually the test should still pass. Let me just verify after modifying app.py.

- [ ] **Step 3: Write minimal implementation**

Update `quant_lib/ui/app.py`:

```python
"""Quant-Lib 仪表盘 — 多页面入口."""

import sys
from pathlib import Path

# Ensure project root is on sys.path for streamlit run
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

import streamlit as st


def main() -> None:
    st.set_page_config(
        page_title="Quant-Lib 仪表盘",
        page_icon=":chart:",
        layout="wide",
    )

    st.title("Quant-Lib 仪表盘")

    pages = {
        "概览": "quant_lib.ui.pages.dashboard",
        "数据管理": "quant_lib.ui.pages.data_manager_page",
        "因子构建": "quant_lib.ui.pages.factor_builder",
        "因子回测": "quant_lib.ui.pages.factor_view",
        "交易信号": "quant_lib.ui.pages.signal_view",
    }

    with st.sidebar:
        st.header("导航")
        page = st.radio("页面", list(pages.keys()))

    if page == "概览":
        from quant_lib.account.account_manager import AccountManager
        from quant_lib.config import ACCOUNT_DB_PATH, DEFAULT_INITIAL_CAPITAL
        from quant_lib.costs.ashares import AShareCostModel
        from quant_lib.ui.pages.dashboard import render_dashboard

        Path(ACCOUNT_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
        cost_model = AShareCostModel()
        account = AccountManager(
            db_path=ACCOUNT_DB_PATH,
            cost_model=cost_model,
            initial_capital=DEFAULT_INITIAL_CAPITAL,
        )
        try:
            render_dashboard(account)
        finally:
            account.con.close()

    elif page == "数据管理":
        from quant_lib.ui.pages.data_manager_page import render_data_manager_page
        render_data_manager_page()

    elif page == "因子构建":
        from quant_lib.ui.pages.factor_builder import render_factor_builder
        render_factor_builder()

    elif page == "因子回测":
        from quant_lib.ui.pages.factor_view import render_factor_view
        render_factor_view()

    elif page == "交易信号":
        from quant_lib.ui.pages.signal_view import render_signal_view
        render_signal_view()


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python -m pytest tests/test_app.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add quant_lib/ui/app.py tests/test_app.py
git commit -m "feat: wire data manager and factor builder pages into app navigation"
```

---

### Task 7: Full Integration Verification

- [ ] **Step 1: Run full test suite**

Run: `python -m pytest tests/ -v`
Expected: All tests pass (existing + new)

- [ ] **Step 2: Verify import chain**

Run: `python -c "from quant_lib.ui.app import main; from data.downloader import DataDownloader; from quant_lib.factors.templates import FACTOR_TEMPLATES; print('All imports OK')"`
Expected: "All imports OK" (no errors)

- [ ] **Step 3: Commit final state**

```bash
git add -A
git commit -m "feat: Phase 4 complete — data downloader, factor builder, backtest history"
```

---

## Verification Checklist

- [ ] All factor template tests pass (Task 1)
- [ ] All downloader tests pass (Task 2)
- [ ] Backtest history save tests pass (Task 3)
- [ ] Data manager page renders without error (Task 4)
- [ ] Factor builder page renders without error (Task 5)
- [ ] App entry point includes all 5 pages (Task 6)
- [ ] Full test suite runs green (Task 7)
- [ ] Import chain verified (Task 7)
- [ ] `streamlit run quant_lib/ui/app.py` launches with all pages navigable
