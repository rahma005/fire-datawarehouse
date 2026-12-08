"""Smoke test: every page of the Streamlit app runs without an exception."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
PAGES = ["app.py", "views/home.py", "views/dashboard.py", "views/olap_queries.py",
         "views/insights.py", "views/data_quality.py", "views/documentation.py"]


@pytest.mark.parametrize("page", PAGES)
def test_page_runs(page):
    at = AppTest.from_file(str(ROOT / page), default_timeout=120).run()
    assert not at.exception, [e.value for e in at.exception]
