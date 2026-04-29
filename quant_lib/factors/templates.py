"""Factor templates — simplified factor building via parameter configuration.

New factor types are added by appending a FactorTemplate to FACTOR_TEMPLATES.
No UI changes needed.
"""

from dataclasses import dataclass
from textwrap import dedent


@dataclass(frozen=True)
class FactorTemplate:
    name: str
    category: str
    code: str
    description: str = ""

    def build_code(self) -> str:
        header = f'"""\n{self.name}\n\nCategory: {self.category}\n'
        if self.description:
            header += f"{self.description}\n"
        header += '"""\n\n'
        return header + dedent(self.code).strip() + "\n"


# ---- Preset templates ---------------------------------------------------

FACTOR_TEMPLATES: list[FactorTemplate] = [
    FactorTemplate(
        name="动量因子",
        category="momentum",
        description="过去N个交易日累计收益率，衡量价格趋势强度。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return df['close'].groupby('symbol').pct_change(20)
""",
    ),
    FactorTemplate(
        name="反转因子",
        category="reversal",
        description="短期负收益，赌均值回归。值为近期收益的相反数。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return -df['close'].groupby('symbol').pct_change(5)
""",
    ),
    FactorTemplate(
        name="波动率因子",
        category="volatility",
        description="过去N个交易日收益率标准差，衡量风险。低波动通常表现更好。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    returns = df['close'].groupby('symbol').pct_change()
    return -returns.groupby('symbol').transform(lambda x: x.rolling(20).std())
""",
    ),
    FactorTemplate(
        name="换手率因子",
        category="turnover",
        description="换手率 = 成交量 / 流通股本。高换手率可能意味着过度关注。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    return -df.groupby('symbol')['volume'].transform(lambda x: x.rolling(5).mean())
""",
    ),
    FactorTemplate(
        name="成交量因子",
        category="volume",
        description="成交量相对变化：当日成交量 / 过去N日均量 - 1。",
        code="""\
import pandas as pd

def compute_factor(df: pd.DataFrame) -> pd.Series:
    avg_vol = df.groupby('symbol')['volume'].transform(lambda x: x.rolling(20).mean())
    return df['volume'] / avg_vol - 1
""",
    ),
]
