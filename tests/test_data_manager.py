"""Tests for quant_lib.data.data_manager — DataManager class."""

import duckdb
import pandas as pd
import pytest

from quant_lib.data.data_manager import DataManager


class TestConstructor:
    def test_creates_tables_on_init(self):
        dm = DataManager(db_path=":memory:")
        result = dm.con.execute(
            "SELECT name FROM sqlite_master WHERE type='table'"
        ).fetchall()
        table_names = [r[0] for r in result]
        assert "daily_bars" in table_names

    def test_latest_date_is_none_when_empty(self):
        dm = DataManager(db_path=":memory:")
        assert dm.get_latest_date() is None


class TestIngestBars:
    def test_inserts_dataframe_into_duckdb(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        count = dm.ingest_bars(sample_bars_df)
        assert count > 0
        row_count = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        assert row_count == len(sample_bars_df)

    def test_get_latest_date_after_insert(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        assert dm.get_latest_date() == "2024-06-14"

    def test_upsert_replaces_existing_rows(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        first_row_count = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        dm.ingest_bars(sample_bars_df)
        second_row_count = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        assert second_row_count == first_row_count


class TestGetBars:
    def test_returns_dataframe_with_multiindex(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        df = dm.get_bars()
        assert isinstance(df, pd.DataFrame)
        assert df.index.names == ["trade_date", "symbol"]

    def test_filters_by_date_range(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        df = dm.get_bars(start_date="2024-06-12", end_date="2024-06-13")
        dates = df.index.get_level_values("trade_date").unique()
        assert all(d in (pd.Timestamp("2024-06-12"), pd.Timestamp("2024-06-13")) for d in dates)

    def test_filters_by_symbols(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        df = dm.get_bars(symbols=["000001"])
        syms = df.index.get_level_values("symbol").unique()
        assert list(syms) == ["000001"]

    def test_returns_expected_default_fields(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        df = dm.get_bars()
        expected = {"open", "high", "low", "close", "volume", "adj_close",
                    "prev_close", "change_pct", "is_st", "is_suspended",
                    "is_limit_up", "is_limit_down"}
        assert expected.issubset(set(df.columns))


class TestGetUniverse:
    def test_returns_all_stocks_for_date(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        universe = dm.get_universe("2024-06-10")
        assert len(universe) == 3

    def test_excludes_suspended_stocks(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        universe = dm.get_universe("2024-06-14")
        symbols = set(universe["symbol"])
        assert "000003" not in symbols


class TestGetTradingCalendar:
    def test_returns_datetime_index(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        cal = dm.get_trading_calendar("2024-06-10", "2024-06-14")
        assert isinstance(cal, pd.DatetimeIndex)
        assert len(cal) == 5

    def test_filters_by_date_range(self, sample_bars_df):
        dm = DataManager(db_path=":memory:")
        dm.ingest_bars(sample_bars_df)
        cal = dm.get_trading_calendar("2024-06-12", "2024-06-13")
        assert len(cal) == 2
