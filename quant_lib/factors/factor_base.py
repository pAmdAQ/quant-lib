import inspect
from typing import Callable, Protocol

import pandas as pd


class FactorFunction(Protocol):
    def __call__(self, df: pd.DataFrame) -> pd.Series: ...


def validate_factor(func: Callable) -> bool:
    if not callable(func):
        return False
    try:
        sig = inspect.signature(func)
        params = list(sig.parameters.values())
        required = [p for p in params if p.default is p.empty]
        return len(required) == 1
    except (ValueError, TypeError):
        return False
