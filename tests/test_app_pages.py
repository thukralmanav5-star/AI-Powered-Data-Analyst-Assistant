"""Smoke tests: every sidebar page must open without an error, with and without a dataset."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from utils.sample_data import build_sales_sample

ROOT = Path(__file__).resolve().parent.parent
APP_FILE = str(ROOT / "app.py")

PAGES = [
    "pages/home.py",
    "pages/upload_dataset.py",
    "pages/data_overview.py",
    "pages/data_cleaning.py",
    "pages/eda.py",
    "pages/visual_analytics.py",
    "pages/sql_lab.py",
    "pages/ai_assistant.py",
    "pages/business_insights.py",
    "pages/export_reports.py",
    "pages/settings.py",
]


def new_app() -> AppTest:
    at = AppTest.from_file(APP_FILE, default_timeout=60)
    at.run()
    return at


def add_dataset(at: AppTest) -> None:
    df = build_sales_sample()
    at.session_state["df_original"] = df.copy()
    at.session_state["df_active"] = df.copy()
    at.session_state["dataset_meta"] = {"name": "test.csv", "source": "sample", "rows": len(df), "columns": df.shape[1], "loaded_at": "now"}


def test_app_starts():
    at = new_app()
    assert not at.exception


@pytest.mark.parametrize("page", PAGES)
def test_page_opens_without_dataset(page):
    at = new_app()
    at.switch_page(page).run()
    assert not at.exception, f"{page} raised: {at.exception}"


@pytest.mark.parametrize("page", PAGES)
def test_page_opens_with_dataset(page):
    at = new_app()
    add_dataset(at)
    at.switch_page(page).run()
    assert not at.exception, f"{page} raised: {at.exception}"


def test_sample_button_loads_dataset():
    at = new_app()
    at.button(key="home_load_sample").click().run()
    assert not at.exception
    assert at.session_state["df_active"] is not None
    assert len(at.session_state["df_active"]) > 1000
