"""Tests for quant_lib.account.schema — SQLite DDL for paper trading."""

import sqlite3

import quant_lib.account.schema as sch


class TestAccountStateDDL:
    def test_create_table_string_is_non_empty_sql(self):
        assert isinstance(sch.CREATE_ACCOUNT_STATE, str)
        assert sch.CREATE_ACCOUNT_STATE.startswith("CREATE TABLE")

    def test_ddl_executes_without_error(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_ACCOUNT_STATE)
        con.close()

    def test_table_has_expected_columns(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_ACCOUNT_STATE)
        cursor = con.execute("PRAGMA table_info(account_state)")
        cols = {row[1] for row in cursor.fetchall()}
        assert {"id", "cash", "total_asset"}.issubset(cols)
        con.close()


class TestPositionsDDL:
    def test_create_table_string_is_non_empty_sql(self):
        assert isinstance(sch.CREATE_POSITIONS, str)
        assert sch.CREATE_POSITIONS.startswith("CREATE TABLE")

    def test_ddl_executes_without_error(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_POSITIONS)
        con.close()

    def test_table_has_expected_columns(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_POSITIONS)
        cursor = con.execute("PRAGMA table_info(positions)")
        cols = {row[1] for row in cursor.fetchall()}
        expected = {"symbol", "quantity", "avg_cost", "current_price",
                    "market_value", "weight", "entry_date"}
        assert expected.issubset(cols)
        con.close()


class TestTradesDDL:
    def test_create_table_string_is_non_empty_sql(self):
        assert isinstance(sch.CREATE_TRADES, str)
        assert sch.CREATE_TRADES.startswith("CREATE TABLE")

    def test_ddl_executes_without_error(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_TRADES)
        con.close()

    def test_table_has_expected_columns(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_TRADES)
        cursor = con.execute("PRAGMA table_info(trades)")
        cols = {row[1] for row in cursor.fetchall()}
        expected = {"id", "trade_date", "symbol", "action", "price", "quantity",
                    "gross_amount", "commission", "stamp_tax", "net_amount", "reason"}
        assert expected.issubset(cols)
        con.close()


class TestDailyNavDDL:
    def test_create_table_string_is_non_empty_sql(self):
        assert isinstance(sch.CREATE_DAILY_NAV, str)
        assert sch.CREATE_DAILY_NAV.startswith("CREATE TABLE")

    def test_ddl_executes_without_error(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_DAILY_NAV)
        con.close()

    def test_table_has_expected_columns(self):
        con = sqlite3.connect(":memory:")
        con.execute(sch.CREATE_DAILY_NAV)
        cursor = con.execute("PRAGMA table_info(daily_nav)")
        cols = {row[1] for row in cursor.fetchall()}
        expected = {"nav_date", "total_asset", "cash", "stock_value",
                    "daily_return", "cumulative_return"}
        assert expected.issubset(cols)
        con.close()


class TestAllCreateDDL:
    def test_returns_list_of_five_ddl_strings(self):
        assert isinstance(sch.ALL_CREATE, list)
        assert len(sch.ALL_CREATE) == 5
        for ddl in sch.ALL_CREATE:
            assert isinstance(ddl, str)
