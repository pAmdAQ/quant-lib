import pandas as pd


class Constraints:
    def filter_buyable(self, df: pd.DataFrame) -> pd.DataFrame:
        mask = ~df["is_st"] & ~df["is_suspended"] & ~df["is_limit_up"]
        return df[mask].copy()

    def filter_sellable(self, df: pd.DataFrame) -> pd.DataFrame:
        mask = ~df["is_suspended"] & ~df["is_limit_down"]
        return df[mask].copy()

    def is_suspended(self, row: pd.Series) -> bool:
        return bool(row["is_suspended"])

    def is_limit_up(self, row: pd.Series) -> bool:
        return bool(row["is_limit_up"])

    def is_limit_down(self, row: pd.Series) -> bool:
        return bool(row["is_limit_down"])
