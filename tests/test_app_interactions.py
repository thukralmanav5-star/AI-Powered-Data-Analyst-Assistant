"""Click-through tests: drive the real pages the way a user would."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from utils.sample_data import build_sales_sample

APP_FILE = str(Path(__file__).resolve().parent.parent / "app.py")


def open_page(page: str, with_data: bool = True, csv_style: bool = False) -> AppTest:
    at = AppTest.from_file(APP_FILE, default_timeout=90)
    at.run()
    if with_data:
        df = build_sales_sample()
        if csv_style:  # dates as text, like a real upload
            df["order_date"] = df["order_date"].dt.strftime("%Y-%m-%d")
        at.session_state["df_original"] = df.copy()
        at.session_state["df_active"] = df.copy()
        at.session_state["dataset_meta"] = {"name": "sales.csv", "source": "upload", "rows": len(df), "columns": df.shape[1], "loaded_at": "now"}
    at.switch_page(page).run()
    assert not at.exception, at.exception
    return at


def markdown_text(at: AppTest) -> str:
    return " ".join(m.value for m in at.markdown)


def test_pages_that_need_data_show_a_prompt_without_it():
    for page in ["pages/data_overview.py", "pages/data_cleaning.py", "pages/eda.py", "pages/sql_lab.py", "pages/ai_assistant.py", "pages/business_insights.py", "pages/export_reports.py", "pages/visual_analytics.py"]:
        at = open_page(page, with_data=False)
        assert "No dataset loaded yet" in markdown_text(at), page


@pytest.mark.parametrize("csv_style", [False, True])
def test_data_pages_render_without_errors(csv_style):
    for page in ["pages/data_overview.py", "pages/eda.py", "pages/business_insights.py", "pages/export_reports.py", "pages/home.py", "pages/settings.py"]:
        at = open_page(page, csv_style=csv_style)
        assert not at.error, f"{page}: {[e.value for e in at.error]}"


def test_overview_shows_real_numbers():
    at = open_page("pages/data_overview.py")
    text = markdown_text(at)
    assert "2,015" in text  # row count of the sample
    assert any("duplicate" in w.value.lower() for w in at.warning)


def test_business_insights_show_expected_findings():
    for csv_style in (False, True):
        text = markdown_text(open_page("pages/business_insights.py", csv_style=csv_style))
        for expected in ("Sales overview", "Duplicate rows found", "Top category", "Customer concentration", "Unusually large transactions"):
            assert expected in text, (csv_style, expected)


def test_every_visual_analytics_chart_type_renders():
    at = open_page("pages/visual_analytics.py")
    for kind in at.selectbox(key="va_kind").options:
        at.selectbox(key="va_kind").set_value(kind).run()
        assert not at.exception, f"{kind}: {at.exception}"
        assert not at.warning, f"{kind}: {[w.value for w in at.warning]}"


def test_visual_analytics_line_chart_with_text_dates():
    at = open_page("pages/visual_analytics.py", csv_style=True)
    at.selectbox(key="va_kind").set_value("Line (over time)").run()
    assert not at.exception and not at.warning


def test_cleaning_removes_duplicates_then_undo_and_reset():
    at = open_page("pages/data_cleaning.py")
    before = len(at.session_state["df_active"])
    at.button(key="dup_btn").click().run()
    assert not at.exception and not at.error
    after = len(at.session_state["df_active"])
    assert after == before - 15 and len(at.session_state["cleaning_log"]) == 1

    at.button(key="undo_btn").click().run()
    assert len(at.session_state["df_active"]) == before and at.session_state["cleaning_log"] == []

    at.button(key="dup_btn").click().run()
    at.button(key="reset_btn").click().run()
    assert len(at.session_state["df_active"]) == before


def test_cleaning_fill_missing_and_error_messages():
    at = open_page("pages/data_cleaning.py")
    at.selectbox(key="fill_col").set_value("discount").run()
    at.selectbox(key="fill_method").set_value("Median").run()
    at.button(key="fill_btn").click().run()
    assert not at.exception
    assert at.session_state["df_active"]["discount"].isna().sum() == 0

    at.button(key="outlier_remove").click().run()  # quantity outliers exist; the default column is the first number column
    assert not at.exception

    at.button(key="trim_btn").click().run()  # nothing selected -> friendly error, not a crash
    assert at.error and "at least one" in at.error[0].value


def test_assistant_answers_and_declines():
    at = open_page("pages/ai_assistant.py")
    assert any("not a language model" in i.value or "Rule-based" in i.value for i in at.info)
    at.chat_input[0].set_value("Top 5 products by revenue").run()
    assert not at.exception
    history = at.session_state["chat_history"]
    assert history[-1]["table"] is not None and len(history[-1]["table"]) == 5

    at.chat_input[0].set_value("Why did my sales fall?").run()
    assert "not a language model" in at.session_state["chat_history"][-1]["answer"]


def test_assistant_example_button_runs():
    at = open_page("pages/ai_assistant.py", csv_style=True)
    at.button(key="example_0").click().run()
    assert not at.exception and len(at.session_state["chat_history"]) == 1


def test_sql_lab_runs_safe_query_and_blocks_unsafe_one():
    at = open_page("pages/sql_lab.py")
    at.text_area(key="sql_text").set_value("SELECT region, COUNT(*) AS n FROM data GROUP BY region ORDER BY n DESC").run()
    at.button(key="sql_run").click().run()
    assert not at.exception and not at.error
    assert at.session_state["sql_history"]

    at.text_area(key="sql_text").set_value("DROP TABLE data").run()
    at.button(key="sql_run").click().run()
    assert at.error and "Blocked" in at.error[0].value
    at.text_area(key="sql_text").set_value("SELECT COUNT(*) AS n FROM data").run()
    at.button(key="sql_run").click().run()
    assert not at.error  # the table is intact


def test_sql_lab_example_picker_fills_the_editor():
    at = open_page("pages/sql_lab.py")
    options = at.selectbox(key="sql_example").options
    at.selectbox(key="sql_example").set_value(options[1]).run()
    assert "COUNT(*)" in at.text_area(key="sql_text").value


def test_export_builds_files():
    at = open_page("pages/export_reports.py")
    at.button(key="xl_build").click().run()
    at.button(key="html_build").click().run()
    assert not at.exception and not at.error
    assert at.session_state["export_xlsx"]["data"][:2] == b"PK"
    assert b"<!DOCTYPE html>" in at.session_state["export_html"]["data"]


def test_export_is_invalidated_when_data_changes():
    at = open_page("pages/export_reports.py")
    at.button(key="xl_build").click().run()
    old_version = at.session_state["export_xlsx"]["version"]
    at.switch_page("pages/data_cleaning.py").run()
    at.button(key="dup_btn").click().run()
    assert at.session_state["dataset_version"] != old_version


def test_home_sample_button_and_settings_reset():
    at = open_page("pages/home.py", with_data=False)
    at.button(key="home_load_sample").click().run()
    assert at.session_state["df_active"] is not None
    at.switch_page("pages/settings.py").run()
    at.button(key="reset_session").click().run()
    assert at.session_state["df_active"] is None
