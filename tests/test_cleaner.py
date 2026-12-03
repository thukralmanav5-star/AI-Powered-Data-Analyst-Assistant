import numpy as np
import pandas as pd
import pytest

from utils import cleaner
from utils.cleaner import CleaningError


@pytest.fixture
def df():
    return pd.DataFrame(
        {
            "name": [" Ann", "Bob ", "Bob ", None, "Cy"],
            "score": [10.0, 20.0, 20.0, np.nan, 1000.0],
            "age_text": ["1", "2", "2", "x", "5"],
        }
    )


def test_input_is_never_modified(df):
    before = df.copy()
    cleaner.fill_missing(df, "score", "mean")
    cleaner.drop_duplicates(df)
    cleaner.trim_text(df, ["name"])
    pd.testing.assert_frame_equal(df, before)


def test_drop_duplicates(df):
    result, message = cleaner.drop_duplicates(df)
    assert len(result) == 4 and "1" in message


def test_drop_duplicates_when_none(df):
    with pytest.raises(CleaningError):
        cleaner.drop_duplicates(df.drop_duplicates())


def test_drop_missing_rows(df):
    result, _ = cleaner.drop_missing_rows(df, ["score"])
    assert result["score"].notna().all() and len(result) == 4


@pytest.mark.parametrize("method,expected", [("mean", 262.5), ("median", 20.0), ("mode", 20.0)])
def test_fill_missing_methods(df, method, expected):
    result, _ = cleaner.fill_missing(df, "score", method)
    assert result["score"].isna().sum() == 0
    assert result.loc[3, "score"] == expected


def test_fill_constant_text_and_number(df):
    result, _ = cleaner.fill_missing(df, "name", "constant", "Unknown")
    assert result.loc[3, "name"] == "Unknown"
    result, _ = cleaner.fill_missing(df, "score", "constant", "0")
    assert result.loc[3, "score"] == 0


def test_fill_errors(df):
    with pytest.raises(CleaningError):
        cleaner.fill_missing(df, "name", "mean")
    with pytest.raises(CleaningError):
        cleaner.fill_missing(df, "score", "constant", "abc")
    with pytest.raises(CleaningError):
        cleaner.fill_missing(df, "age_text", "mode")  # no missing values
    with pytest.raises(CleaningError):
        cleaner.fill_missing(df, "nope", "mean")


def test_convert_to_number_reports_failures(df):
    result, message = cleaner.convert_type(df, "age_text", "number")
    assert pd.api.types.is_numeric_dtype(result["age_text"])
    assert result["age_text"].isna().sum() == 1 and "could not be converted" in message


def test_convert_to_datetime_and_text():
    frame = pd.DataFrame({"d": ["2024-01-05", "2024-02-10", "bad"], "n": [1, 2, 3]})
    result, message = cleaner.convert_type(frame, "d", "datetime")
    assert pd.api.types.is_datetime64_any_dtype(result["d"]) and "1 value" in message
    result, _ = cleaner.convert_type(frame, "n", "text")
    assert result["n"].tolist() == ["1", "2", "3"]


def test_trim_text(df):
    result, _ = cleaner.trim_text(df, ["name"])
    assert result.loc[0, "name"] == "Ann" and pd.isna(result.loc[3, "name"])
    with pytest.raises(CleaningError):
        cleaner.trim_text(result, ["name"])


def test_change_case(df):
    result, _ = cleaner.change_text_case(df, "name", "upper")
    assert result.loc[0, "name"] == " ANN"
    with pytest.raises(CleaningError):
        cleaner.change_text_case(df, "score", "upper")


def test_outliers_remove_and_cap():
    frame = pd.DataFrame({"v": [10, 11, 12, 13, 12, 11, 10, 500]})
    removed, _ = cleaner.handle_outliers(frame, "v", "remove")
    assert len(removed) == 7
    capped, _ = cleaner.handle_outliers(frame, "v", "cap")
    assert len(capped) == 8 and capped["v"].max() < 500
    with pytest.raises(CleaningError):
        cleaner.handle_outliers(removed, "v", "remove")


def test_drop_columns(df):
    result, _ = cleaner.drop_columns(df, ["age_text"])
    assert "age_text" not in result.columns
    with pytest.raises(CleaningError):
        cleaner.drop_columns(df, list(df.columns))
    with pytest.raises(CleaningError):
        cleaner.drop_columns(df, [])
