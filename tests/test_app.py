"""Tests for quant_lib.ui.app — Streamlit entry point."""

from streamlit.testing.v1 import AppTest


class TestAppEntryPoint:
    def test_app_loads_without_error(self):
        at = AppTest.from_string("""
import streamlit as st
from quant_lib.ui.app import main

main()
""")
        at.run()
        assert not at.exception

    def test_app_has_page_title(self):
        at = AppTest.from_string("""
import streamlit as st
from quant_lib.ui.app import main

main()
""")
        at.run()
        assert not at.exception
        assert len(at.title) > 0
