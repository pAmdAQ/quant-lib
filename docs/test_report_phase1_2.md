# Phase 1 & 2 Code Review Report

**Date:** 2026-04-29
**Reviewer:** Senior Code Reviewer
**Scope:** All 14 source modules + 17 test files (151 tests)
**Test result:** 151 passed, 0 failed, 0 skipped

---

## 1. Overall Summary

| Metric | Value |
|---|---|
| Total tests | 151 |
| Passed | 151 (100%) |
| Failed | 0 |
| Source modules | 14 |
| Test modules | 14 (plus conftest.py) |

**Overall assessment:** The implementation is solid and functional. The architecture follows the plan faithfully, with clean separation between data, factors, costs, constraints, signals, account management, and the backtest orchestrator. Tests are well-structured with realistic fixtures (in-memory DuckDB and SQLite databases rather than mocks). However, several bugs were found in the account manager's total_asset calculation and in the cost model's slippage application. The backtest engine ignores its `db_path` constructor parameter, preventing result persistence. Several modules have missing edge-case handling.

---

## 2. Per-Module Breakdown

### 2.1 `quant_lib/config.py` -- Global Defaults

**Tests:** 13 tests in `tests/test_config.py`

**What IS tested:**
- Every default constant value (capital, max_positions, max_weight, commission, stamp_tax, slippage, paths, operational params)

**What is NOT tested:**
- No dynamic/runtime configuration mechanism exists (all module-level constants)
- No environment variable overrides
- No validation that referenced paths are writable

**Code quality notes:**
- Good: clean, simple, well-organized constants
- Concern: all configuration is hard-coded at the module level; there is no way to override values per-backtest-run or via config file without patching the module. This is acceptable for an MVP but will need attention before production use.

---

### 2.2 `quant_lib/data/schema.py` -- DuckDB DDL

**Tests:** 5 tests in `tests/test_schema.py`

**What IS tested:**
- DDL string validity
- Successful execution against DuckDB
- All required columns present
- Primary key constraint enforcement (duplicate rejection)
- Index DDL structure

**What is NOT tested:**
- Index effectiveness (query plan analysis)
- Behavior with NULL values in columns that should be NOT NULL (currently all columns except `trade_date` and `symbol` allow NULL)

**Code quality notes:**
- Good: clean DDL with appropriate column types and defaults
- Good: the `is_st`, `is_suspended`, `is_limit_up`, `is_limit_down` columns store pre-computed constraint flags, enabling fast filters
- Suggestion: the primary key uses `(trade_date, symbol)`, which is correct. Consider adding explicit NOT NULL constraints for open/high/low/close/volume.

---

### 2.3 `quant_lib/data/data_manager.py` -- DataManager

**Tests:** 13 tests in `tests/test_data_manager.py`

**What IS tested:**
- Constructor creates tables in DuckDB
- `ingest_bars` inserts rows and handles upserts
- `get_latest_date` behavior (none when empty, correct after insert)
- `get_bars` returns a MultiIndex DataFrame with correct fields
- `get_bars` date-range and symbol filtering
- `get_universe` returns all stocks and excludes suspended
- `get_trading_calendar` returns DatetimeIndex with date filtering

**What is NOT tested:**
- `ingest_bars` return value correctness (see Issues section)
- Behavior when input DataFrame is missing required columns
- Concurrent access to the same DuckDB file
- `get_universe` excluding ST stocks (test only checks suspended)
- Error handling for malformed dates or symbols

**Issues found:**

| ID | Severity | Location | Description |
|----|----------|----------|-------------|
| DM-1 | Suggestion | `data_manager.py:34` | `ingest_bars` return value simplifies to `len(df)` algebraically -- it never reports the actual count of newly inserted rows. The formula `abs(new_count - existing) + (len(df) - abs(new_count - existing))` always equals `len(df)`. If the intent was to report how many NEW rows were added, the formula is wrong. If the intent was just to return the input row count, the complex expression is misleading. |
| DM-2 | Important | `data_manager.py:47-48` | `get_bars` with `fields=None` does not include `symbol_name` in the default field list. The `_DEFAULT_FIELDS` list omits `symbol_name`. When `get_bars` is called with default fields, the result cannot show stock names. |
| DM-3 | Suggestion | `data_manager.py:60-64` | When the query returns empty results, the method manually constructs an empty DataFrame with the correct MultiIndex. This is good defensive programming, but `pd.to_datetime` of an empty column produces `datetime64[ns]` which is later overwritten by `set_index`. The intermediate conversion is redundant. |

---

### 2.4 `quant_lib/factors/factor_base.py` -- Factor Protocol

**Tests:** 4 tests in `tests/test_factor_base.py`

**What IS tested:**
- `validate_factor` accepts a valid single-parameter function
- `validate_factor` rejects non-callables
- `validate_factor` rejects functions with wrong parameter count
- Protocol type definition exists

**What is NOT tested:**
- Return type validation (only parameter count is checked)
- Functions with default-parameter values (e.g., `def f(df, x=5)`) -- would be accepted
- Callable objects (classes with `__call__`)
- Lambda functions

**Code quality notes:**
- The `validate_factor` function only checks arity (number of required parameters). It does not verify that the parameter is a DataFrame or that the return type is a Series. This is acceptable for the `Protocol` approach since Python uses structural subtyping, but it means bad factors can pass validation.
- The `FactorFunction` protocol is defined but never used at runtime for `isinstance` checks -- it exists only for static analysis.
- Suggestion: consider adding a runtime type check or at minimum documenting that `compute_factor` MUST accept exactly one DataFrame and return a Series.

---

### 2.5 `quant_lib/factors/registry.py` -- FactorRegistry

**Tests:** 9 tests in `tests/test_registry.py`

**What IS tested:**
- `discover` finds `.py` files excluding `_`-prefixed files and non-`.py` files
- `discover` returns empty list for empty directory
- `load_factor` loads valid factor and returns callable
- `load_factor` raises `FactorLoadError` for missing `compute_factor`
- `load_factor` raises `FactorLoadError` for invalid signature
- `inject_factor` writes code to file and makes it loadable
- `inject_factor` raises on invalid code
- `list_factors` returns metadata

**What is NOT tested:**
- File cleanup after failed `inject_factor` (the test checks that the error is raised, but does not verify the file was deleted)
- Loading the same factor twice (module caching in `sys.modules`)
- Factor names that collide with stdlib modules
- Sorted order of `discover` results

**Issues found:**

| ID | Severity | Location | Description |
|----|----------|----------|-------------|
| REG-1 | Important | `registry.py:35` | `sys.modules[name] = module` -- the factor module is registered in `sys.modules` under its short name (e.g., `"momentum"`). If an LLM injects a factor named `"os"` or `"json"`, it would shadow the standard library module. This is a **security concern** for the LLM-injection feature. Recommend namespacing under `quant_lib.factors.user_factors.<name>` or similar. |
| REG-2 | Important | `registry.py:53-55` | When `inject_factor` fails validation, the file is deleted but the module remains in `sys.modules`. Subsequent attempts to inject the same name would load the cached (possibly broken) module instead of the new file. Recommend calling `sys.modules.pop(name, None)` in the cleanup path. |

---

### 2.6 `quant_lib/factors/executor.py` -- FactorExecutor

**Tests:** 11 tests in `tests/test_factor_executor.py`

**What IS tested:**
- `compute` returns a MultiIndex Series
- Result has correct shape and dtype
- Parquet caching works
- Cached results are loaded without recomputation
- `force=True` triggers recomputation
- `compute_all` returns dict of Series
- `compute_all` with empty registry returns empty dict
- `invalidate_cache` (single and all)
- `get_cache_info` (with and without cached data)

**What is NOT tested:**
- Cache freshness logic correctness (the `_cache_fresh` method)
- Behavior when cached parquet file is corrupted
- The `squeeze("columns")` call when the parquet has multiple columns
- Factor computation failing mid-way (no rollback of partial writes)

**Code quality notes:**
- Good: the cache system is straightforward and functional
- Note: `_cache_fresh` checks `latest <= end_date`. This means if data in the DB is newer than the cached factor's `end_date`, the cache is considered stale. Correct logic for daily sync scenarios.
- Suggestion: `_cache_fresh` method signature lacks type hints.

---

### 2.7 `quant_lib/costs/ashares.py` -- AShareCostModel

**Tests:** 12 tests in `tests/test_costs.py`

**What IS tested:**
- Buy has zero stamp tax
- Buy commission calculation and minimum
- Buy slippage increases executed price
- Buy gross/net amounts
- Sell stamp tax calculation
- Sell slippage decreases executed price
- Sell net vs gross comparison
- `estimate_total_cost` for both BUY and SELL

**What is NOT tested:**
- Zero quantity edge case
- Negative price edge case
- Very large values (floating-point overflow)
- A-share-specific rounding rules (commissions in A-shares are typically rounded to 2 decimal places)

**Issues found:**

| ID | Severity | Location | Description |
|----|----------|----------|-------------|
| COST-1 | **Critical** | `ashares.py:18` and `ashares.py:32` | **Slippage is not applied to net_amount.** The `executed_price` incorporates slippage (`price * (1 + SLIPPAGE_RATE)` for buys), but `net_amount` is calculated as `gross_amount + commission` (buy) or `gross_amount - commission - stamp_tax` (sell), using the original `gross_amount` (= `price * quantity`) rather than `executed_price * quantity`. Slippage cost is computed but never actually deducted from cash or reflected in P&L. This means backtest results will be **optimistically biased** -- slippage costs are silently ignored in all money calculations. |
| COST-2 | Important | `ashares.py:15` | The `slippage` field in the return dict reports the SLIPPAGE_RATE constant (0.0005) rather than the actual slippage amount in CNY. The field name `"slippage"` is ambiguous -- it suggests an amount but contains a rate. |
| COST-3 | Suggestion | `ashares.py:5-6` | The `__init__` method is empty. There is no way to configure custom commission rates, min commission, stamp tax, or slippage per instance. All rates are hard-coded from `config.py`. For testing with different rate regimes or multi-market support, this requires monkey-patching. |

---

### 2.8 `quant_lib/engine/constraints.py` -- Constraints

**Tests:** 14 tests in `tests/test_constraints.py`

**What IS tested:**
- `filter_buyable`: excludes ST, suspended, limit-up; keeps normal and limit-down
- `filter_sellable`: excludes suspended, limit-down; keeps ST and limit-up
- `is_suspended`, `is_limit_up`, `is_limit_down` row-level checks

**What is NOT tested:**
- Empty DataFrame input
- DataFrame missing required columns (would get KeyError)
- Non-boolean dtype in constraint columns
- All-True constraints (should return empty, not error)

**Code quality notes:**
- Good: clean single-responsibility methods, correct A-share rules (you CAN sell ST stocks, you CAN sell at limit-up, you CAN buy at limit-down)
- Suggestion: add defensive checks for missing columns with clear error messages, since the input DataFrames come from DataManager which guarantees column presence.

---

### 2.9 `quant_lib/engine/signal_generator.py` -- SignalGenerator

**Tests:** 9 tests in `tests/test_signal_generator.py`

**What IS tested:**
- Generates DataFrame with expected columns
- Ranks by factor value (descending)
- Buys top-N
- Sells held stocks not in top-N
- Respects `max_positions`
- Filters limit-up from buy candidates
- Holds existing positions in top-N (no re-buy)
- Empty factor/universe returns empty DataFrame

**What is NOT tested:**
- Behavior with NaN factor values in ranking
- Multi-date factor Series where `xs` extracts unexpected data
- Stocks that are limit-down in current holdings (currently no sell check for limit-down -- the generator assumes the executor handles it, but the backtest engine does not check either)

**Issues found:**

| ID | Severity | Location | Description |
|----|----------|----------|-------------|
| SIG-1 | Important | `signal_generator.py:64` | Sell threshold logic: `held_count = sum(1 for r in ranked.index if r in held)` counts held stocks in the FULL ranked list (all symbols), then `sell_threshold = self.top_n`. But the buyable universe may filter out top-ranked stocks (ST, suspended, limit_up). A stock ranked #3 overall might be filtered from BUY due to limit_up, but the held stock ranked #4 would be sold because it's not in the raw top-N. The sell threshold should account for universe constraints. |
| SIG-2 | Important | `signal_generator.py:70` | The rank assigned to SELL signals uses `held_count + 1`, which is a constant value for ALL sell signals in a given run. This does not reflect the stock's actual factor rank. |
| SIG-3 | Suggestion | `signal_generator.py:70` | For SELL signals, `factor_value` uses `day_values.get(sym, 0)`. A stock with `NaN` factor value would be silently assigned 0.0, which could mask data quality issues. |
| SIG-4 | Suggestion | `signal_generator.py:31` | `factor_values.xs(trade_date, level="trade_date")` -- the `xs` method with a single label returns a Series by default, which is the desired behavior. However, if the factor_values MultiIndex has additional levels or the date doesn't exist, behavior could be unexpected. The `try/except` catches these, which is good. |

---

### 2.10 `quant_lib/account/schema.py` -- SQLite DDL

**Tests:** 14 tests in `tests/test_account_schema.py`

**What IS tested:**
- All four DDL strings are valid SQL
- All DDL statements execute without error
- All expected columns present in each table
- `ALL_CREATE` list structure

**What is NOT tested:**
- Default value behavior (e.g., `DEFAULT 0.0`, `DEFAULT 'signal'`)
- AUTOINCREMENT on `trades.id`
- Check constraints (none defined)

**Code quality notes:**
- Good: clean schema with all necessary columns for a paper-trading account
- The `account_state` table uses `id INTEGER PRIMARY KEY DEFAULT 1` enforcing a singleton pattern -- good design
- The `trades.reason` column with default `'signal'` supports audit trail
- Suggestion: consider adding a CHECK constraint on `positions.weight >= 0 AND weight <= 1`

---

### 2.11 `quant_lib/account/account_manager.py` -- AccountManager

**Tests:** 22 tests in `tests/test_account_manager.py`

**What IS tested:**
- Constructor initializes all tables and sets initial capital
- Idempotent initialization (calling constructor twice)
- Buy: increases positions, reduces cash, records trade, applies commission
- Sell: reduces/removes position, applies stamp tax
- Cannot sell unheld stock or more than held
- Cannot buy with insufficient cash
- `mark_to_market`: updates price, market value, weight
- `record_daily_nav`: records NAV with stock value
- `reset`: clears all state to initial
- Empty state queries return empty DataFrames

**What is NOT tested:**
- Concurrent SQLite access
- The cumulative_return calculation across multiple NAV records
- Adding to an existing position (buy more of something already held)
- Selling only part of a position when partial sales involve average cost basis

**Issues found:**

| ID | Severity | Location | Description |
|----|----------|----------|-------------|
| ACC-1 | **Critical** | `account_manager.py:103` | **total_asset understated when adding to existing position.** When buying more of an already-held stock (UPDATE branch), line 103 calculates `total_asset = new_cash + price * quantity`. This only accounts for the NEW shares (`quantity`), not the existing shares' market value. For example: hold 1000 shares at market price 10 (value 10000), buy 500 more at 10. `new_cash = old_cash - cost_of_500`. But `total_asset = new_cash + 10 * 500 = new_cash + 5000`. The original 1000 shares (value 10000) are missing from total_asset. The correct formula is `new_cash + price * new_qty` (where `new_qty = old_qty + quantity`) as used in the `market_value` column of the UPDATE statement. |
| ACC-2 | Important | `account_manager.py:213-214` | Dead code in `record_daily_nav`: `cumulative_return = (total_asset - initial) / initial` is unconditionally set on line 212, then line 213-214 reads `if prev: cumulative_return = cumulative_return` (no-op). The `prev` variable fetched on line 201-203 is never used. The `cumulative_return` is always computed de novo from initial capital, which is **correct** but the misleading no-op block and unused query should be removed. |
| ACC-3 | Important | `account_manager.py:165-168` | In `mark_to_market`, the method fetches `state = self.get_account_state()` and uses `state["cash"]` for total_asset calculation. If no positions exist for the symbols in `prices`, the total_stock_value is 0, and total_asset = cash (unchanged). This is correct. However, `state["cash"]` is never updated during mark_to_market -- good, since mark-to-market doesn't trade. But if a trade happens between fetching state and computing total_asset (not possible since SQLite is single-threaded in this usage), this would be racy. |
| ACC-4 | Suggestion | `account_manager.py:56-69` | `execute_trade` is a public method that dispatches to private `_execute_buy`/`_execute_sell`. There is no type hint for the return dict, making IDE autocomplete and static analysis less effective. Consider using TypedDict for trade results. |

---

### 2.12 `quant_lib/performance/metrics.py` -- Performance Metrics

**Tests:** 10 tests in `tests/test_metrics.py`

**What IS tested:**
- Returns all expected keys
- Total return positive for growth, zero for flat, positive for decline's negative CAGR
- CAGR approximately matches expected compounding
- Sharpe ratio high for steady growth, ~0 for flat NAV
- Max drawdown near 0 for steady growth, exact 0 for flat, detects V-shaped decline

**What is NOT tested:**
- Very short NAV series (< 2 points)
- NAV with NaN values
- Very large drawdowns (e.g., -90%)
- Different `periods_per_year` values
- Negative NAV (theoretical but possible)

**Code quality notes:**
- Good: clean, mathematically correct implementation
- Good: handles edge case of `< 2` data points gracefully
- Suggestion: CAGR formula assumes equally-spaced data. For irregularly-spaced NAV data, consider using `(end_val / start_val) ** (periods_per_year / len(returns)) - 1` with actual calendar days.

---

### 2.13 `quant_lib/engine/backtest_engine.py` -- BacktestEngine

**Tests:** 8 tests in `tests/test_backtest_engine.py`

**What IS tested:**
- Returns dict with `nav_series`, `trade_log`, `metrics`, `positions_final`
- NAV series is non-empty
- First NAV near initial capital
- Metrics are computed (sharpe, max_drawdown, cagr)
- Trade log and positions_final are DataFrames
- Respects `top_n`
- Works with file-based DB

**What is NOT tested:**
- Empty trading calendar
- `max_weight` constraint effectiveness
- The `db_path` parameter functionality (see bug below)
- The sell-then-buy execution order (sells happen before buys to free up cash -- this is tested implicitly)
- Factor with NaN values causing no signals

**Issues found:**

| ID | Severity | Location | Description |
|----|----------|----------|-------------|
| BE-1 | **Critical** | `backtest_engine.py:21-24` and `backtest_engine.py:34-38` | **`db_path` constructor parameter is accepted but never stored.** The `__init__` method accepts `db_path: str` but does NOT assign it to `self.db_path` or any instance variable. The `run()` method hardcodes `db_path=":memory:"` (line 35). This means: (a) every backtest run uses an in-memory account that is lost after the run, (b) the engine cannot persist results to disk, (c) the test `test_uses_file_based_db` passes only because AccountManager is constructed with `db_path=db_path` directly in the test's setup, but the engine's `db_path` parameter is still unused. Fix: store `self.db_path = db_path` in `__init__` and pass `db_path=self.db_path` in `run()`. |
| BE-2 | Important | `backtest_engine.py:98-104` | Buy quantity calculation: `qty = int(per_stock_cash / price)` may produce 0 when price exceeds the per-stock cash allocation. Then `qty = max(qty, 100)` forces a minimum of 100 shares (A-share lot size). The subsequent `cost["net_amount"] > cash` check (line 110) guards against overspending, but the minimum-lot enforcement could cause buying a stock that shouldn't have been bought if its price is very high relative to the cash allocation. |
| BE-3 | Important | `backtest_engine.py:78` | When selling, `price = prices.get(sym, sig.get("factor_value", 0))` -- if a symbol is not in `prices` (shouldn't happen for held stocks, but could if data is inconsistent), the fallback is `factor_value`, which is NOT a price. This could cause selling at the wrong price. |
| BE-4 | Important | `backtest_engine.py:100` | When buying, `price = prices.get(sym, sig.get("factor_value", 0))` -- same issue as BE-3. Factor values are NOT prices. A fallback of 0 would cause division by zero or invalid quantity calculations downstream. |
| BE-5 | Important | `backtest_engine.py:103` | `per_stock_cash = min(available, state["cash"] / max(len(buys), 1))` -- `state["cash"]` is fetched once before the buy loop (line 93), but each buy reduces cash. By the 3rd or 4th buy in a single day, the allocated per_stock_cash may exceed the remaining cash. The cost check on line 110 catches this, but it means some valid buys at the end of the list may be skipped even if they would fit within the original max_weight constraint. Consider recomputing available cash after each buy. |
| BE-6 | Suggestion | `backtest_engine.py:47-49` | The fallback for an empty calendar returns `compute_metrics(pd.Series([initial_capital]))` which returns all zeros. This is correct but the `nav_series` in the return dict is an empty Series, while `metrics` comes from a single-element Series. The inconsistency (empty nav vs. metrics from [initial_capital]) could confuse downstream consumers. |

---

### 2.14 `factors/example_momentum.py` -- Example Factor

**Tests:** No dedicated tests. Used indirectly through `tests/test_backtest_engine.py` and `tests/test_factor_executor.py` which use in-line factor code strings.

**Issues found:**

| ID | Severity | Location | Description |
|----|----------|----------|-------------|
| FAC-1 | Important | `example_momentum.py:7` | `pct_change(20)` requires at least 20 bars per symbol to produce non-NaN values. The test fixtures only provide 5 bars, meaning this factor would return all NaN when used with test data. The factor itself is correct, but there is no documentation of the minimum data requirement. |
| FAC-2 | Suggestion | `example_momentum.py:6` | The `compute_factor` function correctly follows the `(df: pd.DataFrame) -> pd.Series` contract. Good example for users. |

---

### 2.15 `quant_lib/ui/data_loading.py` -- UI Data Loading Helpers

**Tests:** 6 tests in `tests/test_data_loading.py`

**What IS tested:**
- `load_dashboard_data` returns nav, positions, trades
- Empty account returns empty frames
- `load_factor_list` returns factor names
- Empty registry returns empty list
- `load_backtest_results` returns metrics, nav, trade_log
- `load_signal_data` returns signals DataFrame
- No data returns empty DataFrame

**What is NOT tested:**
- Error propagation from underlying modules
- `load_signal_data` with an account that has existing positions

**Code quality notes:**
- Good: dependency injection pattern -- all dependencies (data_manager, registry, executor) are passed as parameters
- Good: pure functions that wrap orchestrator logic without side effects
- The `load_signal_data` function hardcodes `current_positions=[]`, meaning it always generates signals as if no positions are held. For a dashboard that shows next-day signals given current positions, this would need modification.

---

## 3. Issues Summary (by severity)

### Critical (must fix before production)

| ID | Module | Description |
|----|--------|-------------|
| COST-1 | `costs/ashares.py` | **Slippage cost not applied to net_amount.** Slippage increases/decreases executed_price but is never reflected in cash deductions or P&L. Backtest results are optimistically biased. |
| ACC-1 | `account/account_manager.py` | **total_asset understated when adding to existing position.** Only new shares' value counted; existing shares' market value is missing from total_asset. |
| BE-1 | `engine/backtest_engine.py` | **`db_path` constructor parameter ignored.** Every backtest run uses in-memory account; no result persistence possible. |

### Important (should fix before production)

| ID | Module | Description |
|----|--------|-------------|
| REG-1 | `factors/registry.py` | Factor modules registered in `sys.modules` under bare names -- can shadow stdlib. Security risk for LLM injection feature. |
| REG-2 | `factors/registry.py` | Failed `inject_factor` leaves module in `sys.modules` cache despite file cleanup. |
| COST-2 | `costs/ashares.py` | Return dict field `"slippage"` contains rate (0.0005) not amount (CNY). Misleading field name. |
| ACC-2 | `account/account_manager.py` | Dead no-op code block in `record_daily_nav` with unused variable `prev`. |
| SIG-1 | `engine/signal_generator.py` | Sell threshold doesn't account for buyable universe filtering. |
| SIG-2 | `engine/signal_generator.py` | SELL rank is a constant, not actual factor rank. |
| BE-2 | `engine/backtest_engine.py` | Minimum lot enforcement (qty=max(qty,100)) may cause unintended buys for high-price stocks. |
| BE-3 | `engine/backtest_engine.py` | Sell fallback price uses factor_value instead of real price. |
| BE-4 | `engine/backtest_engine.py` | Buy fallback price uses factor_value instead of real price. |
| BE-5 | `engine/backtest_engine.py` | per_stock_cash calculated once before buy loop, not recomputed after each purchase. |
| DM-2 | `data/data_manager.py` | Default fields omit `symbol_name`. |

### Suggestions (nice to have)

| ID | Module | Description |
|----|--------|-------------|
| DM-1 | `data/data_manager.py` | `ingest_bars` return value algebraically simplifies to `len(df)`. |
| DM-3 | `data/data_manager.py` | Redundant datetime conversion in empty-result path. |
| COST-3 | `costs/ashares.py` | Empty `__init__` prevents per-instance cost configuration. |
| ACC-3 | `account/account_manager.py` | No type hints on trade result dict. |
| ACC-4 | `account/account_manager.py` | Single-row state management could use TypedDict. |
| SIG-3 | `engine/signal_generator.py` | NaN factor values silently become 0.0 in sell signals. |
| BE-6 | `engine/backtest_engine.py` | Inconsistent nav vs metrics fallback for empty calendar. |
| FAC-1 | `factors/example_momentum.py` | No documentation of minimum data requirement (20 bars). |

---

## 4. Recommendations

### 4.1 Immediate bug fixes (blocking)

1. **Fix slippage in cost model (COST-1):** Change `net_amount` calculations in both `compute_buy_cost` and `compute_sell_cost` to use `executed_price * quantity` instead of `gross_amount`:

   ```python
   # compute_buy_cost
   net_amount = executed_price * quantity + commission
   
   # compute_sell_cost
   net_amount = executed_price * quantity - commission - stamp_tax
   ```

2. **Fix total_asset in buy-with-existing-position (ACC-1):** Change line 103 to use `_total_stock_value()` after position update, or use `price * new_qty`:

   ```python
   # After position UPDATE, before account_state UPDATE:
   total_stock = self._total_stock_value()
   self.con.execute(
       "UPDATE account_state SET cash=?, total_asset=? WHERE id=1",
       (new_cash, new_cash + total_stock),
   )
   ```

3. **Fix db_path passthrough (BE-1):** Add `self.db_path = db_path` to `__init__` and change `run()` to use `db_path=self.db_path`:

   ```python
   def __init__(self, data_manager, registry, executor, db_path: str) -> None:
       self.dm = data_manager
       self.registry = registry
       self.executor = executor
       self.cost_model = AShareCostModel()
       self.constraints = Constraints()
       self.db_path = db_path  # ADD THIS LINE
   ```

### 4.2 Design improvements

4. **Namespaced factor registration (REG-1):** Instead of `sys.modules[name] = module`, use a prefixed name:
   ```python
   sys.modules[f"quant_lib.factors.user.{name}"] = module
   ```

5. **Fallback prices (BE-3, BE-4):** When a symbol is not in `prices`, the code should log a warning and skip the trade rather than using `factor_value` as a price. A factor value of 0.15 is NOT a valid stock price.

6. **Recalculate per-stock cash dynamically (BE-5):** After each buy in the loop, recalculate remaining cash:
   ```python
   state = account.get_account_state()
   available = state["cash"] * max_weight
   per_stock_cash = min(available, state["cash"] / max(remaining_buys, 1))
   ```

### 4.3 Test coverage gaps to address

7. **Add integration test:** A single end-to-end test that runs `mock_data -> ingest -> factor_compute -> backtest -> metrics` with a known expected result would catch regressions across module boundaries.

8. **Test `record_daily_nav` across multiple days:** Verify that `cumulative_return` and `daily_return` are computed correctly across a sequence of NAV records.

9. **Test adding to existing position:** The buy-with-existing test only tests initial buy and full sell. Add a test that buys 500 shares, then buys 500 more, then verifies total_asset, avg_cost, and quantity.

10. **Test cost model with real-world A-share rounding:** A-share commissions are rounded to 2 decimal places in practice. Verify behavior with odd share counts and prices.

### 4.4 Documentation

11. Add docstrings to all public methods, especially `AccountManager.execute_trade` and `BacktestEngine.run`.
12. Document the minimum data requirements for factors in the example factor file.
13. Document that `constraints.py` assumes input DataFrames have `is_st`, `is_suspended`, `is_limit_up`, `is_limit_down` columns.

---

## 5. Test Statistics

| Test file | Tests | Focus |
|-----------|-------|-------|
| `test_config.py` | 13 | Config constants |
| `test_schema.py` | 5 | DuckDB DDL |
| `test_data_manager.py` | 13 | DataManager CRUD |
| `test_factor_base.py` | 4 | Factor validation |
| `test_registry.py` | 9 | FactorRegistry lifecycle |
| `test_factor_executor.py` | 11 | Factor computation & caching |
| `test_costs.py` | 12 | AShareCostModel |
| `test_constraints.py` | 14 | Buyable/sellable filters |
| `test_signal_generator.py` | 9 | Signal generation |
| `test_account_schema.py` | 14 | SQLite DDL |
| `test_account_manager.py` | 22 | Trading & portfolio ops |
| `test_metrics.py` | 10 | Performance metrics |
| `test_backtest_engine.py` | 8 | Orchestration |
| `test_data_loading.py` | 6 | UI data helpers |
| **Total** | **151** | |

All 151 tests pass.

---

## 6. Architecture Alignment

The implementation aligns well with the CLAUDE.md design principles:

| Principle | Status |
|-----------|--------|
| Factor decoupling (pure `df -> Series`) | **Compliant** -- `FactorFunction` protocol enforces this |
| Backtest reality (costs, ST, suspensions, limits) | **Partially compliant** -- costs are modeled but slippage not applied to P&L (COST-1); constraints filtering works correctly |
| Daily workflow | **Compliant** -- DataManager sync, FactorExecutor compute, AccountManager mark-to-market, SignalGenerator produce signals |
| DuckDB for time-series | **Compliant** -- DuckDB used for market data with proper indexes |
| TDD mandatory | **Compliant** -- 151 tests with good coverage |
| Modular for LLM integration | **Compliant** -- FactorRegistry supports `inject_factor` for LLM-generated code |

---

*End of report*
