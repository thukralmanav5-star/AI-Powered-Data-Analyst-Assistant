"""Read CSV and Excel files into pandas DataFrames with friendly error messages.

Nothing in this file imports Streamlit, so it can be tested with plain pytest.
"""

from __future__ import annotations

import csv
import io
from pathlib import Path

import pandas as pd

from utils.config import ALLOWED_EXTENSIONS, MAX_ROWS, MAX_UPLOAD_MB

# utf-8-sig also reads plain UTF-8. latin-1 can decode any bytes, so it is the last resort.
CSV_ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")


class DatasetLoadError(Exception):
    """Raised with a message that is safe to show directly to the user."""


def _extension(filename: str) -> str:
    return Path(filename).suffix.lower()


def validate_file(file_bytes: bytes, filename: str) -> None:
    """Check type, emptiness and size before trying to parse."""
    if _extension(filename) not in ALLOWED_EXTENSIONS:
        allowed = ", ".join(ALLOWED_EXTENSIONS)
        raise DatasetLoadError(f"'{filename}' is not a supported file type. Please upload one of: {allowed}.")
    if len(file_bytes) == 0:
        raise DatasetLoadError("This file is empty. Please choose a file that contains data.")
    if len(file_bytes) > MAX_UPLOAD_MB * 1024 * 1024:
        raise DatasetLoadError(f"This file is larger than the {MAX_UPLOAD_MB} MB limit.")


def get_sheet_names(file_bytes: bytes, filename: str) -> list[str]:
    """Return sheet names for Excel files, or an empty list for CSV files."""
    validate_file(file_bytes, filename)
    if _extension(filename) != ".xlsx":
        return []
    try:
        with pd.ExcelFile(io.BytesIO(file_bytes), engine="openpyxl") as workbook:
            return list(workbook.sheet_names)
    except Exception as exc:
        raise DatasetLoadError(
            "Could not open this Excel file. It may be damaged or password-protected."
        ) from exc


def _detect_encoding(file_bytes: bytes) -> str:
    for encoding in CSV_ENCODINGS:
        try:
            file_bytes.decode(encoding)
            return encoding
        except UnicodeDecodeError:
            continue
    return "latin-1"


def _detect_delimiter(sample_text: str) -> str:
    try:
        return csv.Sniffer().sniff(sample_text, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _read_csv(file_bytes: bytes) -> pd.DataFrame:
    encoding = _detect_encoding(file_bytes)
    sample = file_bytes[:20000].decode(encoding, errors="ignore")
    delimiter = _detect_delimiter(sample)
    try:
        return pd.read_csv(io.BytesIO(file_bytes), sep=delimiter, encoding=encoding)
    except pd.errors.EmptyDataError as exc:
        raise DatasetLoadError("This CSV file has no data in it.") from exc
    except pd.errors.ParserError as exc:
        raise DatasetLoadError(
            "This CSV file could not be read. Check that every row has the same number of columns."
        ) from exc


def _read_excel(file_bytes: bytes, sheet_name: str | None) -> pd.DataFrame:
    try:
        return pd.read_excel(io.BytesIO(file_bytes), sheet_name=sheet_name or 0, engine="openpyxl")
    except ValueError as exc:
        raise DatasetLoadError(f"Could not find the sheet '{sheet_name}' in this workbook.") from exc
    except Exception as exc:
        raise DatasetLoadError("Could not read this Excel file. It may be damaged.") from exc


def _tidy(df: pd.DataFrame) -> tuple[pd.DataFrame, list[str]]:
    """Light, safe tidying only. Real cleaning belongs to the Data Cleaning page (Phase 3)."""
    notes: list[str] = []

    # Column names: text, no stray spaces, never blank, always unique.
    seen: dict[str, int] = {}
    names: list[str] = []
    renamed = False
    for position, column in enumerate(df.columns, start=1):
        name = str(column).strip() or f"column_{position}"
        if name in seen:
            seen[name] += 1
            name = f"{name}_{seen[name]}"
        seen[name] = seen.get(name, 1)
        renamed = renamed or name != column
        names.append(name)
    df.columns = names
    if renamed:
        notes.append("Some column names were trimmed or made unique.")

    empty_columns = [c for c in df.columns if df[c].isna().all()]
    if empty_columns:
        df = df.drop(columns=empty_columns)
        notes.append(f"Removed {len(empty_columns)} completely empty column(s).")

    before = len(df)
    df = df.dropna(how="all")
    if len(df) < before:
        notes.append(f"Removed {before - len(df)} completely empty row(s).")

    return df.reset_index(drop=True), notes


def load_dataset(file_bytes: bytes, filename: str, sheet_name: str | None = None) -> tuple[pd.DataFrame, list[str]]:
    """Parse an uploaded file. Returns (DataFrame, notes about what was tidied)."""
    validate_file(file_bytes, filename)

    if _extension(filename) == ".csv":
        df = _read_csv(file_bytes)
    else:
        df = _read_excel(file_bytes, sheet_name)

    df, notes = _tidy(df)

    if df.shape[1] == 0 or df.shape[0] == 0:
        raise DatasetLoadError("No data rows were found in this file. Check that it has a header row and at least one row of data.")
    if len(df) > MAX_ROWS:
        raise DatasetLoadError(f"This dataset has {len(df):,} rows. The limit is {MAX_ROWS:,} rows.")

    return df, notes
