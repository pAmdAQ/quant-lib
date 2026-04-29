# Phase 4: Data Downloader, Factor Builder, Backtest History

> Design spec — 2026-04-30

## Goal

Enable interactive data operations from the Streamlit web UI:
- Pull real A-share daily bars via akshare
- Build factors through a simplified parameter-based interface
- Persist backtest results for future comparison

## Architecture

Two new UI pages plus one shared data module, all built on the existing Phase 3 foundation.

```
quant_lib/
├── data/
│   └── downloader.py          # NEW - akshare download logic (no Streamlit dependency)
├── quant_lib/ui/pages/
│   ├── data_manager_page.py   # NEW - data sync UI page
│   └── factor_builder.py      # NEW - simplified factor creation page
```

## Components

### 1. DataDownloader (`data/downloader.py`)

Pure data-fetching module, no Streamlit dependency. Testable independently. Reusable by scheduled jobs.

```
class DataDownloader:
    def download_index_constituents(index_code: str) -> pd.DataFrame
    def download_daily_bars(symbols: list[str], start: str, end: str) -> pd.DataFrame
    def sync_to_duckdb(df: pd.DataFrame, dm: DataManager) -> int
```

- `index_code`: "000300" (CSI 300), "000905" (CSI 500), etc.
- Incremental sync: skip existing (trade_date, symbol) pairs
- Returns count of new rows inserted

Extensibility: APScheduler wraps `DataDownloader` for timed sync later — no changes to downloader itself.

### 2. Data Manager Page (`ui/pages/data_manager_page.py`)

Streamlit page for data operations:
- Dropdown: select index (CSI 300, CSI 500)
- Date range picker: start/end date
- "Sync Data" button: downloads and ingests bars, shows progress
- Status display: latest date in DB, total symbol count, total bar count

### 3. Factor Builder (`ui/pages/factor_builder.py`)

Simplified factor creation through the registry pattern:

```
@dataclass
class FactorTemplate:
    name: str
    category: str
    params: dict  # {"window": 20, "holding": 5}

    def build_code(self) -> str
    def default_params(self) -> dict
```

Preset templates: momentum, reversal, volatility, turnover, volume.

UI flow:
- Select factor type from dropdown (with description)
- Adjust parameters via sliders/spinners
- Preview generated code in a code block
- Name the factor and save → writes `.py` to `factors/` directory

Extensibility: new factor types = new `FactorTemplate` registration. No UI changes needed. Templates already define their params, so a future multi-step wizard just reads the same param definitions.

### 4. Backtest History Table

New SQLite table in account database:

```sql
CREATE TABLE IF NOT EXISTS backtest_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    factor_name TEXT NOT NULL,
    start_date TEXT NOT NULL,
    end_date TEXT NOT NULL,
    top_n INTEGER NOT NULL,
    metrics TEXT NOT NULL,  -- JSON: {cagr, sharpe_ratio, max_drawdown, ...}
    trade_count INTEGER NOT NULL DEFAULT 0
);
```

`factor_view.py` writes to this table on each successful backtest run. A future "Backtest History" page reads from it.

## Data Flow

```
User clicks "Sync Data" in data_manager_page
  → DataDownloader.download_index_constituents("000300")
  → DataDownloader.download_daily_bars(symbols, start, end)
  → DataManager.ingest_bars(df)
  → UI shows updated counts

User configures factor in factor_builder
  → FactorTemplate.build_code() generates Python source
  → Write to factors/{name}.py
  → FactorRegistry discovers it on next reload
  → Available immediately in factor_view backtest
```

## Testing

- `tests/test_downloader.py` — unit tests with mocked akshare responses
- `tests/test_data_manager_page.py` — AppTest for page rendering + logic tests
- `tests/test_factor_builder.py` — AppTest + template generation tests
- `tests/test_factor_templates.py` — each template generates valid, executable code

## Constraints

- All datetime timezone-naive (Asia/Shanghai)
- DuckDB for bar storage, SQLite for backtest history
- Factor templates must output code compatible with existing `factor_base.py` contract: `(df: pd.DataFrame) -> pd.Series`
- UI pages accept dependencies as parameters for testability (consistent with Phase 3 pattern)
