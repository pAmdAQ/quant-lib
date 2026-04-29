import importlib.util
import os
import sys
from pathlib import Path
from typing import Callable

from quant_lib.factors.factor_base import validate_factor


class FactorLoadError(Exception):
    pass


class FactorRegistry:
    def __init__(self, factors_dir: str) -> None:
        self.factors_dir = Path(factors_dir).resolve()

    def discover(self) -> list[str]:
        if not self.factors_dir.is_dir():
            return []
        names = []
        for f in sorted(self.factors_dir.iterdir()):
            if f.suffix == ".py" and not f.name.startswith("_"):
                names.append(f.stem)
        return names

    def load_factor(self, name: str) -> Callable:
        file_path = self.factors_dir / f"{name}.py"
        if not file_path.is_file():
            raise FactorLoadError(f"Factor file not found: {file_path}")
        spec = importlib.util.spec_from_file_location(name, str(file_path))
        if spec is None or spec.loader is None:
            raise FactorLoadError(f"Cannot load factor module: {name}")
        module = importlib.util.module_from_spec(spec)
        sys.modules[name] = module
        spec.loader.exec_module(module)
        func = getattr(module, "compute_factor", None)
        if func is None:
            raise FactorLoadError(
                f"Factor '{name}' missing compute_factor function"
            )
        if not validate_factor(func):
            raise FactorLoadError(
                f"Factor '{name}' has invalid compute_factor signature"
            )
        return func

    def inject_factor(self, name: str, code: str) -> str:
        file_path = self.factors_dir / f"{name}.py"
        file_path.write_text(code, encoding="utf-8")
        try:
            self.load_factor(name)
        except FactorLoadError:
            os.remove(str(file_path))
            raise
        return str(file_path)

    def list_factors(self) -> list[dict]:
        result = []
        for name in self.discover():
            result.append({
                "name": name,
                "file_path": str(self.factors_dir / f"{name}.py"),
            })
        return result
