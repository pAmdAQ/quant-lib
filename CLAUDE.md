# A-Share Quantitative System (MVP+)

## Context
A local-first, daily-frequency quantitative trading platform for A-shares. The system enables factor research, historical backtesting, and daily paper trading signal generation.

## Technical Stack
- **Data**: AkShare (Source), DuckDB (OLAP Storage)
- **Engine**: Pandas/VectorBT (Vectorized Computing)
- **Account**: SQLite (Portfolio & Trade Logs)
- **UI**: Streamlit (Web Dashboard)

## Project Structure
- `/data`: DuckDB files & local parquet cache.
- `/factors`: Python scripts for factor logic (LLM-injectable).
- `/core`: Data manager, Backtest engine, Account tracker.
- `/ui`: Streamlit pages.

## Key Design Principles
1. **Factor Decoupling**: Factors must be pure functions: `(df: pd.DataFrame) -> pd.Series`.
2. **Backtest Reality**: Include 0.13% slippage/tax. Handle ST, suspensions, and limit-up/down.
3. **Daily Workflow**: Sync data (16:00) -> Compute Factors -> Update Account -> Generate Next-day Signals.

## Development Tasks
1. **Data Sync**: Implement `akshare` daily bars downloader with DuckDB incremental storage.
2. **Factor Engine**: Create a loader that dynamically executes scripts in `/factors`.
3. **Backtester**: Implement a vectorized cross-sectional rank-based backtest engine.
4. **Simulator**: Build a SQLite-backed portfolio manager with daily settlement logic.
5. **Dashboard**: A Streamlit UI showing NAV curve and tomorrow's Buy/Sell signals.

## Guidelines
- Prioritize `DuckDB` for high-performance time-series queries.
- Ensure all datetime objects are timezone-naive (Asia/Shanghai context).
- Keep code modular for future LLM integration (Function-as-a-Factor).
- Minimalist UI: Focus on data accuracy over aesthetics.
- **TDD mandatory**: Tests first, watch them fail, then implement.
