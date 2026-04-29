from quant_lib.config import COMMISSION_RATE, MIN_COMMISSION, STAMP_TAX_RATE, SLIPPAGE_RATE


class AShareCostModel:
    def __init__(self) -> None:
        pass

    def compute_buy_cost(self, price: float, quantity: int) -> dict:
        gross_amount = price * quantity
        commission = max(gross_amount * COMMISSION_RATE, MIN_COMMISSION)
        executed_price = price * (1 + SLIPPAGE_RATE)
        return {
            "stamp_tax": 0.0,
            "commission": commission,
            "slippage": SLIPPAGE_RATE,
            "executed_price": executed_price,
            "gross_amount": gross_amount,
            "net_amount": executed_price * quantity + commission,
        }

    def compute_sell_cost(self, price: float, quantity: int) -> dict:
        gross_amount = price * quantity
        commission = max(gross_amount * COMMISSION_RATE, MIN_COMMISSION)
        stamp_tax = gross_amount * STAMP_TAX_RATE
        executed_price = price * (1 - SLIPPAGE_RATE)
        return {
            "stamp_tax": stamp_tax,
            "commission": commission,
            "slippage": SLIPPAGE_RATE,
            "executed_price": executed_price,
            "gross_amount": gross_amount,
            "net_amount": executed_price * quantity - commission - stamp_tax,
        }

    def estimate_total_cost(self, price: float, quantity: int, action: str) -> float:
        if action == "BUY":
            result = self.compute_buy_cost(price, quantity)
            return result["commission"]
        else:
            result = self.compute_sell_cost(price, quantity)
            return result["commission"] + result["stamp_tax"]
