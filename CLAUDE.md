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

## Development Progress
- [x] Phase 1: Data pipeline (DuckDB schema, DataManager, ingest)
- [x] Phase 2: Factor engine, backtest engine, account manager, costs, performance metrics
- [x] Phase 3: Streamlit UI (dashboard, factor backtest, signal view)
- [ ] Phase 4: Data downloader (akshare → DuckDB), data management UI page
- [ ] Phase 5: Factor builder UI (simplified param-based), backtest history

## Context Compression Protocol
When the session context is compressed, write the following to a memory file before compression is lost:
1. **Active branch/worktree** — which branch/worktree is being worked on
2. **Task progress** — completed tasks vs. remaining, referencing plan steps
3. **Last test results** — pass/fail counts and any failing test names
4. **Uncommitted changes** — brief description of staged/unstaged diffs
5. **Blockers / open questions** — anything unresolved that needs attention
6. **Key decisions made** — design choices and their rationale (why, not just what)

## Guidelines
- Prioritize `DuckDB` for high-performance time-series queries.
- Ensure all datetime objects are timezone-naive (Asia/Shanghai context).
- Keep code modular for future LLM integration (Function-as-a-Factor).
- Minimalist UI: Focus on data accuracy over aesthetics.
- **TDD mandatory**: Tests first, watch them fail, then implement.
