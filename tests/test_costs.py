"""Tests for quant_lib.costs.ashares — A-Share cost model."""

import math

import pytest


class TestBuyCost:
    def test_buy_has_no_stamp_tax(self, cost_model):
        result = cost_model.compute_buy_cost(10.0, 1000)
        assert result["stamp_tax"] == 0.0

    def test_buy_commission_is_rate_times_gross(self, cost_model):
        result = cost_model.compute_buy_cost(10.0, 50000)
        expected = 10.0 * 50000 * 0.00025
        assert math.isclose(result["commission"], expected, rel_tol=1e-9)

    def test_buy_commission_has_minimum_five_cny(self, cost_model):
        result = cost_model.compute_buy_cost(10.0, 100)  # gross = 1000, commission = 0.25
        assert result["commission"] == 5.0

    def test_buy_slippage_increases_executed_price(self, cost_model):
        result = cost_model.compute_buy_cost(10.0, 1000)
        assert result["executed_price"] > 10.0

    def test_buy_returns_gross_amount(self, cost_model):
        result = cost_model.compute_buy_cost(10.0, 1000)
        assert result["gross_amount"] == 10000.0

    def test_buy_net_amount_exceeds_gross(self, cost_model):
        result = cost_model.compute_buy_cost(10.0, 1000)
        assert result["net_amount"] > result["gross_amount"]


class TestSellCost:
    def test_sell_has_stamp_tax(self, cost_model):
        result = cost_model.compute_sell_cost(10.0, 1000)
        assert result["stamp_tax"] > 0.0

    def test_sell_stamp_tax_is_rate_times_gross(self, cost_model):
        result = cost_model.compute_sell_cost(10.0, 1000)
        expected = 10.0 * 1000 * 0.0005
        assert math.isclose(result["stamp_tax"], expected, rel_tol=1e-9)

    def test_sell_slippage_decreases_executed_price(self, cost_model):
        result = cost_model.compute_sell_cost(10.0, 1000)
        assert result["executed_price"] < 10.0

    def test_sell_net_amount_less_than_gross(self, cost_model):
        result = cost_model.compute_sell_cost(10.0, 1000)
        assert result["net_amount"] < result["gross_amount"]


class TestSlippageAppliedToNetAmount:
    def test_buy_net_amount_includes_slippage(self, cost_model):
        """Slippage increases executed price, so net_amount > gross_amount + commission."""
        price, qty = 100.0, 500
        result = cost_model.compute_buy_cost(price, qty)
        # net_amount must equal executed_price * qty + commission
        expected_net = result["executed_price"] * qty + result["commission"]
        assert math.isclose(result["net_amount"], expected_net, rel_tol=1e-9)

    def test_sell_net_amount_includes_slippage(self, cost_model):
        """Slippage decreases proceeds, so net_amount < gross_amount - commission - stamp_tax."""
        price, qty = 100.0, 500
        result = cost_model.compute_sell_cost(price, qty)
        expected_net = result["executed_price"] * qty - result["commission"] - result["stamp_tax"]
        assert math.isclose(result["net_amount"], expected_net, rel_tol=1e-9)


class TestEstimateTotalCost:
    def test_returns_total_fees_for_buy(self, cost_model):
        total = cost_model.estimate_total_cost(10.0, 1000, "BUY")
        assert total > 0.0

    def test_returns_total_fees_for_sell(self, cost_model):
        total = cost_model.estimate_total_cost(10.0, 1000, "SELL")
        assert total > 0.0
