import pandas as pd

from quant_lib.config import DEFAULT_MAX_POSITIONS


class SignalGenerator:
    def __init__(
        self,
        top_n: int = DEFAULT_MAX_POSITIONS,
        max_positions: int = DEFAULT_MAX_POSITIONS,
    ) -> None:
        self.top_n = top_n
        self.max_positions = max_positions

    def generate(
        self,
        factor_values: pd.Series,
        date: str,
        universe: pd.DataFrame,
        current_positions: list[str] | None = None,
    ) -> pd.DataFrame:
        if current_positions is None:
            current_positions = []
        held = set(current_positions)

        if factor_values.empty or universe.empty:
            return pd.DataFrame(columns=["symbol", "action", "rank", "factor_value"])

        trade_date = pd.Timestamp(date)
        try:
            day_values = factor_values.xs(trade_date, level="trade_date")
        except (KeyError, IndexError, TypeError):
            return pd.DataFrame(columns=["symbol", "action", "rank", "factor_value"])

        universe_syms = set(universe["symbol"])

        limit_up_syms = set(
            universe.loc[universe["is_limit_up"], "symbol"]
        ) if "is_limit_up" in universe.columns else set()

        ranked = day_values.sort_values(ascending=False)
        results = []
        buy_count = 0

        for rank, (sym, val) in enumerate(ranked.items(), start=1):
            if sym not in universe_syms:
                continue

            if sym in held:
                continue

            if sym in limit_up_syms:
                continue

            if buy_count >= min(self.top_n, self.max_positions):
                break

            results.append({"symbol": sym, "action": "BUY", "rank": rank, "factor_value": val})
            buy_count += 1

        for sym in held:
            if sym not in universe_syms:
                continue
            held_count = sum(1 for r in ranked.index if r in held)
            sell_threshold = self.top_n
            top_symbols = set(ranked.head(sell_threshold).index)
            if sym not in top_symbols:
                results.append({
                    "symbol": sym, "action": "SELL",
                    "rank": held_count + 1, "factor_value": day_values.get(sym, 0),
                })

        if not results:
            return pd.DataFrame(columns=["symbol", "action", "rank", "factor_value"])
        return pd.DataFrame(results)
