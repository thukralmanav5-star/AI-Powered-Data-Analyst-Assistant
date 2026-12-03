"""Odd datasets must never crash a page. A page may show a friendly message, but never an exception or error box."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

APP_FILE = str(Path(__file__).resolve().parent.parent / "app.py")
PAGES = [
    "pages/home.py", "pages/data_overview.py", "pages/data_cleaning.py", "pages/eda.py", "pages/visual_analytics.py",
    "pages/sql_lab.py", "pages/ai_assistant.py", "pages/business_insights.py", "pages/export_reports.py", "pages/settings.py",
]
rng = np.random.default_rng(0)
CASES = {
    "one column": pd.DataFrame({"a": [1, 2, 3, 4]}),
    "one row": pd.DataFrame({"a": [1], "b": ["x"]}),
    "all text": pd.DataFrame({"name": list("abcdefghij"), "city": list("ababababab")}),
    "numbers only": pd.DataFrame(rng.normal(size=(50, 4)), columns=list("wxyz")),
    "weird names": pd.DataFrame({"Order Date": pd.date_range("2024-01-01", periods=30), "Net $ (USD)": rng.integers(1, 100, 30), "2nd col": list("ab") * 15, "select": range(30)}),
    "empty column": pd.DataFrame({"a": [1, 2, 3, 4, 5], "empty": [np.nan] * 5, "t": list("abcde")}),
    "mixed types": pd.DataFrame({"m": [1, "a", 2.5, None, "b"] * 4, "n": range(20)}),
    "bool and text dates": pd.DataFrame({"flag": [True, False] * 10, "when": [f"2024-01-0{i % 9 + 1}" for i in range(20)], "v": range(20)}),
    "html in values": pd.DataFrame({"<b>col</b>": ["<script>x</script>"] * 5, "v": range(5)}),
    "wide": pd.DataFrame(rng.normal(size=(30, 60)), columns=[f"c{i}" for i in range(60)]),
    "constant": pd.DataFrame({"a": [5] * 20, "b": ["x"] * 20}),
    "infinity": pd.DataFrame({"a": [1.0, np.inf, 3.0, 4.0, 5.0] * 4, "b": range(20)}),
}


@pytest.mark.parametrize("case", list(CASES))
def test_pages_survive_unusual_data(case):
    df = CASES[case]
    at = AppTest.from_file(APP_FILE, default_timeout=90)
    at.run()
    at.session_state["df_original"] = df.copy()
    at.session_state["df_active"] = df.copy()
    at.session_state["dataset_meta"] = {"name": f"{case}.csv", "source": "upload", "rows": len(df), "columns": df.shape[1], "loaded_at": "now"}
    for page in PAGES:
        at.switch_page(page).run()
        assert not at.exception, f"{case} / {page}: {at.exception[0].value}"
        assert not at.error, f"{case} / {page}: {at.error[0].value}"
