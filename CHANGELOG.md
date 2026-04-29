# Changelog

## [0.2.0] - 2026-04-30 — Phase 3: Streamlit UI

### Added
- Multi-page Streamlit dashboard (`quant_lib/ui/app.py`)
- Dashboard page: NAV curve, positions table, trade log
- Factor backtest page: select factor, set date range, run backtest, view metrics & NAV
- Trading signal page: generate next-day BUY/SELL signals
- Data loading layer with pure injectable functions
- AppTest-based integration tests for all UI pages

## [0.1.0] - 2026-04-29 — Phase 1 & 2: Core Engine

### Added
- DuckDB-based daily bars storage with schema and indexes
- DataManager: ingest, query, universe, trading calendar
- Factor registry and executor with dynamic script loading
- Vectorized cross-sectional backtest engine
- SQLite-backed account manager with daily settlement
- A-share cost model (commission, stamp tax, slippage)
- Performance metrics (CAGR, Sharpe, max drawdown)
- 151 tests, all passing
