import numpy as np
import pandas as pd

from utils.columns import all_date_columns, categorical_columns, date_like_text_columns, numeric_columns
from utils.profiler import column_profile, missing_summary, profile_dataset, quality_issues


def test_column_type_helpers(sales):
    assert "revenue" in numeric_columns(sales)
    assert "category" in categorical_columns(sales)
    assert "order_date" not in categorical_columns(sales)


def test_dates_stored_as_text_are_recognised(sales_from_csv):
    assert "order_date" in date_like_text_columns(sales_from_csv)
    assert "order_date" in all_date_columns(sales_from_csv)
    assert "customer_id" not in all_date_columns(sales_from_csv)


def test_profile_numbers(sales):
    profile = profile_dataset(sales)
    assert profile["rows"] == len(sales)
    assert profile["duplicate_rows"] > 0
    assert profile["missing_cells"] > 0
    assert 0 < profile["missing_pct"] < 5


def test_column_profile_one_row_per_column(sales):
    table = column_profile(sales)
    assert len(table) == sales.shape[1]
    assert table.loc[table["Column"] == "region", "Missing"].iloc[0] > 0


def test_missing_summary_only_lists_columns_with_gaps(sales):
    summary = missing_summary(sales)
    assert set(summary["Column"]) == {"region", "discount"}


def test_quality_issues_flags_known_problems(sales):
    text = " ".join(message for _, message in quality_issues(sales))
    assert "duplicate" in text.lower()
    assert "missing" in text.lower()


def test_clean_data_reports_success():
    df = pd.DataFrame({"a": range(30), "b": list("abc") * 10})
    issues = quality_issues(df)
    assert issues[0][0] in ("success", "info")


def test_numbers_and_spaces_stored_as_text_are_flagged():
    df = pd.DataFrame({"amount": ["1,200", "3,400", "560", "780"] * 5, "name": [" a", "b ", "c", "d"] * 5})
    text = " ".join(message for _, message in quality_issues(df))
    assert "Numbers stored as text" in text
    assert "spaces" in text


def test_empty_dataframe_does_not_crash():
    profile = profile_dataset(pd.DataFrame({"a": []}))
    assert profile["rows"] == 0
