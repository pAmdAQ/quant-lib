"""Tests for quant_lib.factors.templates — factor template registry and code generation."""

import importlib.util
import sys
import tempfile
from pathlib import Path

import pandas as pd
import pytest

from quant_lib.factors.templates import (
    FACTOR_TEMPLATES,
    FactorTemplate,
)


def _validate_generated_code(code: str) -> bool:
    """Verify generated code has valid compute_factor function."""
    spec = importlib.util.spec_from_file_location("_test_factor", "/dev/null/_test_factor.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["_test_factor"] = module
    try:
        exec(code, module.__dict__)
    finally:
        del sys.modules["_test_factor"]
    func = getattr(module, "compute_factor", None)
    return func is not None and callable(func)


class TestFactorTemplate:
    def test_build_code_has_required_function(self):
        template = FactorTemplate(
            name="动量因子",
            category="momentum",
            code="import pandas as pd\n\ndef compute_factor(df: pd.DataFrame) -> pd.Series:\n    return df['close'].pct_change(20)",
        )
        code = template.build_code()
        assert "compute_factor" in code
        assert _validate_generated_code(code)

    def test_build_code_includes_docstring(self):
        template = FactorTemplate(
            name="反转因子",
            category="reversal",
            code="import pandas as pd\n\ndef compute_factor(df: pd.DataFrame) -> pd.Series:\n    return -df['close'].pct_change(5)",
        )
        code = template.build_code()
        lines = code.split("\n")
        assert any("反转因子" in line for line in lines)

    def test_build_code_uses_template_code_verbatim(self):
        template = FactorTemplate(
            name="测试因子",
            category="test",
            code="import pandas as pd\n\ndef compute_factor(df: pd.DataFrame) -> pd.Series:\n    return df['volume'] / df['volume'].mean()",
        )
        code = template.build_code()
        assert "df['volume'] / df['volume'].mean()" in code


class TestFactorTemplateRegistry:
    def test_registry_has_preset_templates(self):
        assert len(FACTOR_TEMPLATES) >= 5
        names = [t.name for t in FACTOR_TEMPLATES]
        assert "动量因子" in names
        assert "反转因子" in names
        assert "波动率因子" in names
        assert "换手率因子" in names
        assert "成交量因子" in names

    def test_every_template_builds_valid_code(self):
        for template in FACTOR_TEMPLATES:
            code = template.build_code()
            assert _validate_generated_code(code), f"Template '{template.name}' generates invalid code"

    def test_no_duplicate_template_names(self):
        names = [t.name for t in FACTOR_TEMPLATES]
        assert len(names) == len(set(names))
