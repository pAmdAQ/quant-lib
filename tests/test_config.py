"""Tests for quant_lib.config — global default parameters."""

import quant_lib.config as cfg


class TestDefaultParameters:
    def test_initial_capital_is_one_million_cny(self):
        assert cfg.DEFAULT_INITIAL_CAPITAL == 1_000_000.0

    def test_max_positions_is_twenty(self):
        assert cfg.DEFAULT_MAX_POSITIONS == 20

    def test_max_weight_is_ten_percent(self):
        assert cfg.DEFAULT_MAX_WEIGHT == 0.10

    def test_commission_rate_is_two_point_five_bps(self):
        assert cfg.COMMISSION_RATE == 0.00025

    def test_min_commission_is_five_cny(self):
        assert cfg.MIN_COMMISSION == 5.0

    def test_stamp_tax_rate_is_five_bps_sell_only(self):
        assert cfg.STAMP_TAX_RATE == 0.0005

    def test_slippage_rate_is_five_bps(self):
        assert cfg.SLIPPAGE_RATE == 0.0005


class TestPathDefaults:
    def test_db_path_points_to_data_dir(self):
        assert cfg.DB_PATH == "data/market.duckdb"

    def test_cache_dir_points_to_data_cache(self):
        assert cfg.CACHE_DIR == "data/cache"

    def test_factors_dir_points_to_factors(self):
        assert cfg.FACTORS_DIR == "factors"

    def test_account_db_path_points_to_data_dir(self):
        assert cfg.ACCOUNT_DB_PATH == "data/account.sqlite"


class TestOperationalDefaults:
    def test_min_bars_for_factor_is_sixty(self):
        assert cfg.MIN_BARS_FOR_FACTOR == 60

    def test_max_data_staleness_days_is_three(self):
        assert cfg.MAX_DATA_STALENESS_DAYS == 3
