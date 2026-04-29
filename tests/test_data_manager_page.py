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
