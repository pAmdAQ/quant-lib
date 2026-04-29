import pandas as pd

from quant_lib.account.account_manager import AccountManager
from quant_lib.config import DEFAULT_INITIAL_CAPITAL, DEFAULT_MAX_POSITIONS, DEFAULT_MAX_WEIGHT
from quant_lib.costs.ashares import AShareCostModel
from quant_lib.engine.constraints import Constraints
from quant_lib.engine.signal_generator import SignalGenerator
from quant_lib.performance.metrics import compute_metrics


class BacktestEngine:
    def __init__(
        self,
        data_manager,
        registry,
        executor,
        db_path: str,
    ) -> None:
        self.dm = data_manager
        self.registry = registry
        self.executor = executor
        self.cost_model = AShareCostModel()
        self.constraints = Constraints()
        self.db_path = db_path

    def run(
        self,
        factor_name: str,
        start_date: str,
        end_date: str,
        top_n: int = DEFAULT_MAX_POSITIONS,
        initial_capital: float = DEFAULT_INITIAL_CAPITAL,
        max_weight: float = DEFAULT_MAX_WEIGHT,
    ) -> dict:
        account = AccountManager(
            db_path=self.db_path,
            cost_model=self.cost_model,
            initial_capital=initial_capital,
        )

        sg = SignalGenerator(top_n=top_n, max_positions=top_n)

        calendar = self.dm.get_trading_calendar(start_date, end_date)
        if len(calendar) == 0:
            return {
                "nav_series": pd.Series(dtype=float),
                "trade_log": pd.DataFrame(),
                "metrics": compute_metrics(pd.Series([initial_capital])),
                "positions_final": pd.DataFrame(),
            }

        factor_values = self.executor.compute(factor_name, start_date, end_date, force=True)

        nav_records = []

        for trade_date in calendar:
            date_str = trade_date.strftime("%Y-%m-%d")

            universe = self.dm.get_universe(date_str)
            if universe.empty:
                continue

            prices = dict(zip(universe["symbol"], universe["adj_close"]))

            positions = account.get_positions()
            current_held = positions["symbol"].tolist() if len(positions) > 0 else []

            signals = sg.generate(
                factor_values=factor_values,
                date=date_str,
                universe=universe,
                current_positions=current_held,
            )

            if not signals.empty:
                sells = signals[signals["action"] == "SELL"]
                for _, sig in sells.iterrows():
                    sym = sig["symbol"]
                    price = prices.get(sym, sig.get("factor_value", 0))
                    qty = 0
                    if len(positions) > 0:
                        pos_row = positions[positions["symbol"] == sym]
                        if len(pos_row) > 0:
                            qty = int(pos_row.iloc[0]["quantity"])
                    if qty > 0:
                        account.execute_trade(date_str, sym, "SELL", price, qty, "backtest")

                positions = account.get_positions()
                current_held = positions["symbol"].tolist() if len(positions) > 0 else []

                buys = signals[signals["action"] == "BUY"]
                n_buy = len(buys)
                if n_buy > 0:
                    state = account.get_account_state()
                    available = state["cash"] * max_weight
                    max_slots = top_n - len(current_held)
                    if max_slots > 0:
                        buys = buys.head(max_slots)
                        for _, sig in buys.iterrows():
                            sym = sig["symbol"]
                            price = prices.get(sym, sig.get("factor_value", 0))
                            if price <= 0:
                                continue
                            per_stock_cash = min(available, state["cash"] / max(len(buys), 1))
                            qty = int(per_stock_cash / price)
                            qty = max(qty, 100)
                            qty = qty - (qty % 100)
                            if qty < 100:
                                continue
                            cost = self.cost_model.compute_buy_cost(price, qty)
                            if cost["net_amount"] > account.get_account_state()["cash"]:
                                continue
                            account.execute_trade(date_str, sym, "BUY", price, qty, "backtest")

            account.mark_to_market(date_str, prices)
            account.record_daily_nav(date_str)
            nav_records.append(account.get_account_state())

        nav_df = account.get_nav_history()
        nav_series = (
            nav_df.set_index("nav_date")["total_asset"]
            if not nav_df.empty
            else pd.Series(dtype=float)
        )

        if nav_series.empty:
            nav_series = pd.Series([initial_capital])
            metrics = compute_metrics(nav_series)
        else:
            metrics = compute_metrics(nav_series)

        return {
            "nav_series": nav_series,
            "trade_log": account.get_trade_log(),
            "metrics": metrics,
            "positions_final": account.get_positions(),
        }
