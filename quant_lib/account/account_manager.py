import sqlite3
from pathlib import Path

import pandas as pd

from quant_lib.account.schema import ALL_CREATE
from quant_lib.config import DEFAULT_INITIAL_CAPITAL


class AccountManager:
    def __init__(
        self,
        db_path: str,
        cost_model,
        initial_capital: float = DEFAULT_INITIAL_CAPITAL,
    ) -> None:
        self.db_path = db_path
        self.cost_model = cost_model
        self.initial_capital = initial_capital
        self.con = sqlite3.connect(db_path)
        self.con.row_factory = sqlite3.Row
        for ddl in ALL_CREATE:
            self.con.execute(ddl)
        self._init_account_state()

    def _init_account_state(self) -> None:
        existing = self.con.execute("SELECT COUNT(*) FROM account_state").fetchone()[0]
        if existing == 0:
            self.con.execute(
                "INSERT INTO account_state (id, cash, total_asset) VALUES (1, ?, ?)",
                (self.initial_capital, self.initial_capital),
            )

    def get_account_state(self) -> dict:
        row = self.con.execute("SELECT * FROM account_state WHERE id = 1").fetchone()
        if row is None:
            return {"cash": 0.0, "total_asset": 0.0}
        return dict(row)

    def get_positions(self) -> pd.DataFrame:
        df = pd.read_sql_query("SELECT * FROM positions ORDER BY symbol", self.con)
        return df

    def get_trade_log(self) -> pd.DataFrame:
        df = pd.read_sql_query("SELECT * FROM trades ORDER BY id", self.con)
        if not df.empty:
            df["trade_date"] = pd.to_datetime(df["trade_date"])
        return df

    def get_nav_history(self) -> pd.DataFrame:
        df = pd.read_sql_query("SELECT * FROM daily_nav ORDER BY nav_date", self.con)
        if not df.empty:
            df["nav_date"] = pd.to_datetime(df["nav_date"])
        return df

    def execute_trade(
        self,
        date: str,
        symbol: str,
        action: str,
        price: float,
        quantity: int,
        reason: str = "signal",
    ) -> dict:
        if action == "BUY":
            return self._execute_buy(date, symbol, price, quantity, reason)
        elif action == "SELL":
            return self._execute_sell(date, symbol, price, quantity, reason)
        return {"success": False, "error": f"Unknown action: {action}"}

    def _execute_buy(self, date, symbol, price, quantity, reason):
        cost = self.cost_model.compute_buy_cost(price, quantity)
        net_amount = cost["net_amount"]
        state = self.get_account_state()
        if state["cash"] < net_amount:
            return {"success": False, "error": "Insufficient cash",
                    **cost}

        new_cash = state["cash"] - net_amount

        row = self.con.execute(
            "SELECT quantity, avg_cost FROM positions WHERE symbol = ?", (symbol,)
        ).fetchone()
        if row:
            old_qty = row["quantity"]
            old_cost = row["avg_cost"]
            new_qty = old_qty + quantity
            new_avg_cost = ((old_cost * old_qty) + (price * quantity)) / new_qty
            self.con.execute(
                "UPDATE positions SET quantity=?, avg_cost=?, current_price=?, "
                "market_value=?, weight=0.0, entry_date=? WHERE symbol=?",
                (new_qty, new_avg_cost, price, price * new_qty, date, symbol),
            )
        else:
            self.con.execute(
                "INSERT INTO positions (symbol, quantity, avg_cost, current_price, "
                "market_value, weight, entry_date) VALUES (?, ?, ?, ?, ?, 0.0, ?)",
                (symbol, quantity, price, price, price * quantity, date),
            )

        stock_value = self._total_stock_value()
        self.con.execute(
            "UPDATE account_state SET cash=?, total_asset=? WHERE id=1",
            (new_cash, new_cash + stock_value),
        )

        trade_id = self._record_trade(date, symbol, "BUY", price, quantity, cost,
                                       net_amount, reason)
        self.con.commit()
        return {"success": True, "trade_id": trade_id, **cost}

    def _execute_sell(self, date, symbol, price, quantity, reason):
        row = self.con.execute(
            "SELECT quantity, avg_cost FROM positions WHERE symbol = ?", (symbol,)
        ).fetchone()
        if row is None or row["quantity"] < quantity:
            return {"success": False, "error": "Insufficient position"}

        cost = self.cost_model.compute_sell_cost(price, quantity)
        net_amount = cost["net_amount"]
        state = self.get_account_state()
        new_cash = state["cash"] + net_amount
        old_qty = row["quantity"]
        new_qty = old_qty - quantity

        if new_qty == 0:
            self.con.execute("DELETE FROM positions WHERE symbol = ?", (symbol,))
        else:
            new_avg_cost = row["avg_cost"]
            self.con.execute(
                "UPDATE positions SET quantity=?, current_price=?, "
                "market_value=?, weight=0.0 WHERE symbol=?",
                (new_qty, price, price * new_qty, symbol),
            )

        stock_value = self._total_stock_value()
        self.con.execute(
            "UPDATE account_state SET cash=?, total_asset=? WHERE id=1",
            (new_cash, new_cash + stock_value),
        )

        trade_id = self._record_trade(date, symbol, "SELL", price, quantity, cost,
                                       net_amount, reason)
        self.con.commit()
        return {"success": True, "trade_id": trade_id, **cost}

    def _record_trade(self, date, symbol, action, price, quantity, cost, net_amount, reason):
        cursor = self.con.execute(
            "INSERT INTO trades (trade_date, symbol, action, price, quantity, "
            "gross_amount, commission, stamp_tax, net_amount, reason) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (date, symbol, action, price, quantity,
             cost["gross_amount"], cost["commission"], cost["stamp_tax"],
             net_amount, reason),
        )
        return cursor.lastrowid

    def _total_stock_value(self) -> float:
        row = self.con.execute("SELECT SUM(market_value) FROM positions").fetchone()
        return row[0] if row[0] is not None else 0.0

    def mark_to_market(self, date: str, prices: dict[str, float]) -> None:
        state = self.get_account_state()
        total_stock_value = 0.0
        for symbol, price in prices.items():
            row = self.con.execute(
                "SELECT quantity FROM positions WHERE symbol = ?", (symbol,)
            ).fetchone()
            if row is None:
                continue
            qty = row["quantity"]
            market_value = price * qty
            total_stock_value += market_value
            self.con.execute(
                "UPDATE positions SET current_price=?, market_value=? WHERE symbol=?",
                (price, market_value, symbol),
            )

        total_asset = state["cash"] + total_stock_value

        for symbol, price in prices.items():
            row = self.con.execute(
                "SELECT market_value FROM positions WHERE symbol = ?", (symbol,)
            ).fetchone()
            if row and total_asset > 0:
                weight = row["market_value"] / total_asset
                self.con.execute(
                    "UPDATE positions SET weight=? WHERE symbol=?", (weight, symbol),
                )

        self.con.execute(
            "UPDATE account_state SET total_asset=? WHERE id=1", (total_asset,),
        )
        self.con.commit()

    def record_daily_nav(self, nav_date: str) -> None:
        state = self.get_account_state()
        stock_value = self._total_stock_value()
        total_asset = state["cash"] + stock_value
        initial = self.initial_capital

        prev = self.con.execute(
            "SELECT cumulative_return FROM daily_nav ORDER BY nav_date DESC LIMIT 1"
        ).fetchone()
        prev_asset = self.con.execute(
            "SELECT total_asset FROM daily_nav ORDER BY nav_date DESC LIMIT 1"
        ).fetchone()

        daily_return = 0.0
        if prev_asset:
            daily_return = (total_asset - prev_asset["total_asset"]) / prev_asset["total_asset"]

        cumulative_return = (total_asset - initial) / initial
        if prev:
            cumulative_return = cumulative_return

        self.con.execute(
            "INSERT OR REPLACE INTO daily_nav (nav_date, total_asset, cash, stock_value, "
            "daily_return, cumulative_return) VALUES (?, ?, ?, ?, ?, ?)",
            (nav_date, total_asset, state["cash"], stock_value, daily_return, cumulative_return),
        )
        self.con.commit()

    def reset(self) -> None:
        self.con.execute("DELETE FROM daily_nav")
        self.con.execute("DELETE FROM trades")
        self.con.execute("DELETE FROM positions")
        self.con.execute("DELETE FROM account_state")
        self.con.execute(
            "INSERT INTO account_state (id, cash, total_asset) VALUES (1, ?, ?)",
            (self.initial_capital, self.initial_capital),
        )
        self.con.commit()
