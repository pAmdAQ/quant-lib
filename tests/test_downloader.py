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
