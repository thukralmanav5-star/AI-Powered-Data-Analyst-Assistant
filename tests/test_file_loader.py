import io

import pandas as pd
import pytest

from utils.file_loader import DatasetLoadError, get_sheet_names, load_dataset


def test_loads_simple_csv():
    df, notes = load_dataset(b"a,b\n1,2\n3,4\n", "data.csv")
    assert list(df.columns) == ["a", "b"]
    assert len(df) == 2
    assert notes == []


def test_detects_semicolon_delimiter():
    df, _ = load_dataset(b"a;b\n1;2\n3;4\n", "data.csv")
    assert list(df.columns) == ["a", "b"]


def test_reads_latin1_text():
    df, _ = load_dataset("name,city\nJos\u00e9,Z\u00fcrich\n".encode("latin-1"), "data.csv")
    assert df["name"][0] == "Jos\u00e9"


def test_single_column_csv():
    df, _ = load_dataset(b"value\n1\n2\n3\n", "data.csv")
    assert list(df.columns) == ["value"]
    assert len(df) == 3


def test_rejects_empty_file():
    with pytest.raises(DatasetLoadError):
        load_dataset(b"", "data.csv")


def test_rejects_unsupported_extension():
    with pytest.raises(DatasetLoadError):
        load_dataset(b"hello", "notes.txt")


def test_rejects_header_only_csv():
    with pytest.raises(DatasetLoadError):
        load_dataset(b"a,b\n", "data.csv")


def test_rejects_oversized_file(monkeypatch):
    monkeypatch.setattr("utils.file_loader.MAX_UPLOAD_MB", 0)
    with pytest.raises(DatasetLoadError):
        load_dataset(b"a,b\n1,2\n", "data.csv")


def test_column_names_are_unique():
    df, _ = load_dataset(b"a,a,\n1,2,3\n", "data.csv")
    assert len(set(df.columns)) == len(df.columns)


def test_drops_fully_empty_rows_and_columns():
    df, notes = load_dataset(b"a,b,c\n1,2,\n,,\n3,4,\n", "data.csv")
    assert df.shape == (2, 2)
    assert len(notes) == 2


def _excel_bytes() -> bytes:
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame({"x": [1, 2]}).to_excel(writer, sheet_name="First", index=False)
        pd.DataFrame({"y": [3, 4, 5]}).to_excel(writer, sheet_name="Second", index=False)
    return buffer.getvalue()


def test_excel_sheet_names_and_selection():
    data = _excel_bytes()
    assert get_sheet_names(data, "book.xlsx") == ["First", "Second"]
    df, _ = load_dataset(data, "book.xlsx", "Second")
    assert list(df.columns) == ["y"]
    assert len(df) == 3


def test_csv_has_no_sheets():
    assert get_sheet_names(b"a\n1\n", "data.csv") == []


def test_damaged_excel_rejected():
    with pytest.raises(DatasetLoadError):
        get_sheet_names(b"this is not an excel file", "book.xlsx")
    with pytest.raises(DatasetLoadError):
        load_dataset(b"this is not an excel file", "book.xlsx")
