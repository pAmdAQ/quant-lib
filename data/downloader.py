"""A-share data downloader via akshare. No Streamlit dependency — testable independently."""

import pandas as pd

from quant_lib.data.data_manager import DataManager

_DAILY_BAR_COLUMNS = [
    "trade_date", "symbol", "symbol_name",
    "open", "high", "low", "close", "volume", "amount",
    "adj_close", "prev_close", "change_pct", "adj_factor",
    "is_st", "is_suspended", "is_limit_up", "is_limit_down",
]


class DataDownloader:
    def download_index_constituents(self, index_code: str = "000300") -> pd.DataFrame:
        import akshare as ak
        df = ak.index_stock_cons_csindex(index_code)
        df = df.rename(columns={
            "成分券代码": "symbol",
            "成分券名称": "symbol_name",
        })
        df["symbol"] = df["symbol"].astype(str).str.zfill(6)
        return df[["symbol", "symbol_name"]]

    def download_daily_bars(
        self,
        symbols: list[str],
        start_date: str,
        end_date: str,
    ) -> pd.DataFrame:
        import akshare as ak

        all_frames = []
        for sym in symbols:
            try:
                df = ak.stock_zh_a_hist(
                    symbol=sym,
                    period="daily",
                    start_date=start_date.replace("-", ""),
                    end_date=end_date.replace("-", ""),
                    adjust="qfq",
                )
                if df.empty:
                    continue
                df = df.rename(columns={
                    "日期": "trade_date",
                    "股票代码": "symbol",
                    "开盘": "open",
                    "最高": "high",
                    "最低": "low",
                    "收盘": "close",
                    "成交量": "volume",
                    "成交额": "amount",
                    "涨跌幅": "change_pct",
                })
                df["trade_date"] = pd.to_datetime(df["trade_date"])
                df["symbol"] = str(sym).zfill(6)
                df["symbol_name"] = ""
                df["prev_close"] = df["close"].shift(1)
                df["adj_close"] = df["close"]
                df["adj_factor"] = 1.0
                df["is_st"] = False
                df["is_suspended"] = False
                df["is_limit_up"] = False
                df["is_limit_down"] = False
                for col in _DAILY_BAR_COLUMNS:
                    if col not in df.columns:
                        df[col] = None
                all_frames.append(df[_DAILY_BAR_COLUMNS])
            except Exception:
                continue

        if not all_frames:
            return pd.DataFrame(columns=_DAILY_BAR_COLUMNS)
        return pd.concat(all_frames, ignore_index=True)

    def sync_to_duckdb(self, df: pd.DataFrame, dm: DataManager) -> int:
        if df.empty:
            return 0
        cols = [c for c in _DAILY_BAR_COLUMNS if c in df.columns]
        before = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        dm.ingest_bars(df[cols])
        after = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        return after - before

    def get_db_status(self, dm: DataManager) -> dict:
        total = dm.con.execute("SELECT COUNT(*) FROM daily_bars").fetchone()[0]
        symbols = dm.con.execute(
            "SELECT COUNT(DISTINCT symbol) FROM daily_bars"
        ).fetchone()[0]
        latest = dm.get_latest_date()
        return {
            "total_bars": total,
            "total_symbols": symbols,
            "latest_date": latest or "N/A",
        }
