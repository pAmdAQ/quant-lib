from pathlib import Path

import duckdb
import pandas as pd

from quant_lib.config import DB_PATH
from quant_lib.data.schema import CREATE_DAILY_BARS, CREATE_INDEXES

_DEFAULT_FIELDS = [
    "open", "high", "low", "close", "volume",
    "adj_close", "prev_close", "change_pct",
    "is_st", "is_suspended", "is_limit_up", "is_limit_down",
]


class DataManager:
    def __init__(self, db_path: str | None = None) -> None:
        if db_path is None:
            db_path = str(Path(DB_PATH).resolve())
        self.db_path = db_path
        self.con = duckdb.connect(db_path)
        self.con.execute(CREATE_DAILY_BARS)
        for idx_ddl in CREATE_INDEXES:
            self.con.execute(idx_ddl)

    def ingest_bars(self, df: pd.DataFrame) -> int:
        existing = self.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        self.con.register("_ingest_df", df)
        self.con.execute("""
            INSERT OR REPLACE INTO daily_bars
            SELECT * FROM _ingest_df
        """)
        new_count = self.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        return abs(new_count - existing) + (len(df) - abs(new_count - existing))

    def get_latest_date(self) -> str | None:
        row = self.con.execute("SELECT MAX(trade_date) FROM daily_bars").fetchone()
        if row is None or row[0] is None:
            return None
        return str(row[0])

    def get_bars(
        self,
        symbols: list[str] | None = None,
        start_date: str = "2000-01-01",
        end_date: str | None = None,
        fields: list[str] | None = None,
    ) -> pd.DataFrame:
        if fields is None:
            fields = list(_DEFAULT_FIELDS)
        cols = ", ".join(fields)
        where = ["trade_date >= ?", "trade_date <= ?"]
        params: list = [start_date, end_date or "2099-12-31"]
        if symbols:
            placeholders = ", ".join(["?"] * len(symbols))
            where.append(f"symbol IN ({placeholders})")
            params.extend(symbols)
        sql = f"SELECT trade_date, symbol, {cols} FROM daily_bars WHERE {' AND '.join(where)} ORDER BY trade_date, symbol"
        df = self.con.execute(sql, params).df()
        if df.empty:
            df = pd.DataFrame(columns=["trade_date", "symbol"] + fields)
            df["trade_date"] = pd.to_datetime(df["trade_date"])
        else:
            df["trade_date"] = pd.to_datetime(df["trade_date"])
        return df.set_index(["trade_date", "symbol"])

    def get_universe(self, date: str) -> pd.DataFrame:
        df = self.con.execute(
            "SELECT symbol, symbol_name, adj_close, is_limit_up, is_limit_down "
            "FROM daily_bars "
            "WHERE trade_date = ? AND is_suspended = FALSE AND is_st = FALSE "
            "ORDER BY symbol",
            [date],
        ).df()
        return df

    def get_trading_calendar(self, start_date: str, end_date: str) -> pd.DatetimeIndex:
        rows = self.con.execute(
            "SELECT DISTINCT trade_date FROM daily_bars "
            "WHERE trade_date >= ? AND trade_date <= ? "
            "ORDER BY trade_date",
            [start_date, end_date],
        ).fetchall()
        return pd.DatetimeIndex([r[0] for r in rows])
