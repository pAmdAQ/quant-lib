"""Tests for quant_lib.data.schema — DuckDB DDL."""

import duckdb
import quant_lib.data.schema as sch


class TestDailyBarsDDL:
    def test_create_table_string_is_non_empty_sql(self):
        assert isinstance(sch.CREATE_DAILY_BARS, str)
        assert sch.CREATE_DAILY_BARS.startswith("CREATE TABLE")

    def test_ddl_executes_without_error(self):
        con = duckdb.connect(":memory:")
        con.execute(sch.CREATE_DAILY_BARS)
        con.close()

    def test_table_has_all_required_columns(self):
        con = duckdb.connect(":memory:")
        con.execute(sch.CREATE_DAILY_BARS)
        cols = {
            row[3]
            for row in con.execute(
                "SELECT * FROM information_schema.columns WHERE table_name = 'daily_bars'"
            ).fetchall()
        }
        required = {
            "trade_date", "symbol", "symbol_name",
            "open", "high", "low", "close", "volume", "amount",
            "adj_close", "prev_close", "change_pct", "adj_factor",
            "is_st", "is_suspended", "is_limit_up", "is_limit_down",
        }
        assert required.issubset(cols)
        con.close()

    def test_primary_key_enforces_uniqueness(self):
        con = duckdb.connect(":memory:")
        con.execute(sch.CREATE_DAILY_BARS)
        con.execute(
            "INSERT INTO daily_bars(trade_date, symbol, open, high, low, close, volume) "
            "VALUES ('2024-01-02', '000001', 10.0, 10.5, 9.8, 10.2, 1000000)"
        )
        try:
            con.execute(
                "INSERT INTO daily_bars(trade_date, symbol, open, high, low, close, volume) "
                "VALUES ('2024-01-02', '000001', 10.0, 10.5, 9.8, 10.2, 1000000)"
            )
            inserted = True
        except Exception:
            inserted = False
        assert not inserted, "Should reject duplicate (trade_date, symbol)"
        con.close()


class TestIndexes:
    def test_create_indexes_are_non_empty(self):
        assert isinstance(sch.CREATE_INDEXES, list)
        assert len(sch.CREATE_INDEXES) > 0
        for idx_ddl in sch.CREATE_INDEXES:
            assert idx_ddl.strip().startswith("CREATE INDEX")
