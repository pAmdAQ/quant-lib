"""Tests for quant_lib.ui.pages.factor_builder — factor creation UI."""

import os
import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from quant_lib.factors.registry import FactorRegistry
from quant_lib.factors.templates import FACTOR_TEMPLATES


class TestFactorBuilderLogic:
    def test_template_build_code_is_valid_factor(self, tmp_path):
        """Generated code must pass FactorRegistry validation."""
        template = FACTOR_TEMPLATES[0]
        code = template.build_code()
        registry = FactorRegistry(str(tmp_path))
        registry.inject_factor("test_built", code)
        factors = registry.discover()
        assert "test_built" in factors

    def test_all_templates_pass_validation(self, tmp_path):
        """Every preset template must generate valid factor code."""
        registry = FactorRegistry(str(tmp_path))
        for template in FACTOR_TEMPLATES:
            code = template.build_code()
            injected_path = registry.inject_factor(template.category, code)
            assert os.path.isfile(injected_path)

    def test_template_params_are_accessible(self):
        """Templates expose their parameters for UI form generation."""
        template = FACTOR_TEMPLATES[0]
        assert template.name
        assert template.category
        assert template.description
        assert template.code
        assert "compute_factor" in template.build_code()


class TestFactorBuilderRendering:
    def test_page_renders_without_error(self):
        at = AppTest.from_file("quant_lib/ui/pages/factor_builder.py")
        at.run()
        assert not at.exception
