import json
import os
from datetime import datetime
from pathlib import Path

import pandas as pd

from quant_lib.data.data_manager import DataManager
from quant_lib.factors.registry import FactorRegistry


class FactorExecutor:
    def __init__(
        self,
        data_manager: DataManager,
        registry: FactorRegistry,
        cache_dir: str,
    ) -> None:
        self.dm = data_manager
        self.registry = registry
        self.cache_dir = Path(cache_dir)

    def compute(
        self,
        factor_name: str,
        start_date: str,
        end_date: str,
        force: bool = False,
    ) -> pd.Series:
        cache_path = self.cache_dir / f"{factor_name}.parquet"
        meta_path = self.cache_dir / f"{factor_name}.meta.json"

        if not force and self._cache_fresh(cache_path, meta_path, end_date):
            result = pd.read_parquet(cache_path).squeeze("columns")
            result.name = None
            return result

        func = self.registry.load_factor(factor_name)
        df = self.dm.get_bars(start_date=start_date, end_date=end_date)
        result = func(df)

        cache_path.parent.mkdir(parents=True, exist_ok=True)
        result.to_frame("value").to_parquet(cache_path)
        meta_path.write_text(json.dumps({
            "factor_name": factor_name,
            "computed_at": datetime.now().isoformat(),
            "data_end_date": end_date,
        }))

        return result

    def compute_all(
        self,
        start_date: str,
        end_date: str,
        force: bool = False,
    ) -> dict[str, pd.Series]:
        results = {}
        for name in self.registry.discover():
            results[name] = self.compute(name, start_date, end_date, force)
        return results

    def invalidate_cache(self, factor_name: str | None = None) -> None:
        if factor_name is not None:
            for ext in (".parquet", ".meta.json"):
                p = self.cache_dir / f"{factor_name}{ext}"
                if p.is_file():
                    os.remove(str(p))
        else:
            for p in self.cache_dir.iterdir():
                if p.is_file():
                    os.remove(str(p))

    def get_cache_info(self) -> pd.DataFrame:
        rows = []
        for p in self.cache_dir.glob("*.meta.json"):
            data = json.loads(p.read_text())
            rows.append(data)
        if not rows:
            return pd.DataFrame()
        return pd.DataFrame(rows)

    def _cache_fresh(self, cache_path, meta_path, end_date):
        if not cache_path.is_file() or not meta_path.is_file():
            return False
        latest = self.dm.get_latest_date()
        if latest is None:
            return False
        return latest <= end_date
