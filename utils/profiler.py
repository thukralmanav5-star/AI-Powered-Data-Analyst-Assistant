"""Dataset profiling: shape, column types, missing values and data-quality checks."""

from __future__ import annotations

import pandas as pd
from pandas.api import types as pdt

from utils.columns import categorical_columns, date_like_text_columns, datetime_columns, is_numeric, numeric_columns

KIND_NUMBER = "Number"
KIND_DATE = "Date/time"
KIND_TEXT = "Text"
KIND_BOOL = "Yes/No"


def column_kind(series: pd.Series) -> str:
    if pdt.is_bool_dtype(series):
        return KIND_BOOL
    if is_numeric(series):
        return KIND_NUMBER
    if pdt.is_datetime64_any_dtype(series):
        return KIND_DATE
    return KIND_TEXT


def _safe_duplicates(df: pd.DataFrame) -> int:
    try:
        return int(df.duplicated().sum())
    except TypeError:  # unhashable values such as lists
        return 0


def _safe_nunique(series: pd.Series) -> int:
    try:
        return int(series.nunique(dropna=True))
    except TypeError:
        return int(series.astype(str).nunique())


def profile_dataset(df: pd.DataFrame) -> dict:
    """Headline numbers about the whole dataset."""
    cells = max(df.size, 1)
    missing = int(df.isna().sum().sum())
    return {
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "missing_cells": missing,
        "missing_pct": missing / cells * 100,
        "duplicate_rows": _safe_duplicates(df),
        "memory_mb": float(df.memory_usage(deep=True).sum() / 1024**2),
        "numeric_columns": len(numeric_columns(df)),
        "text_columns": len(categorical_columns(df)),
        "date_columns": len(datetime_columns(df)),
    }


def column_profile(df: pd.DataFrame) -> pd.DataFrame:
    """One row per column: type, missing values, unique values and an example."""
    rows = []
    total = max(len(df), 1)
    for column in df.columns:
        series = df[column]
        non_null = series.dropna()
        example = "" if non_null.empty else str(non_null.iloc[0])[:40]
        missing = int(series.isna().sum())
        rows.append(
            {
                "Column": column,
                "Type": column_kind(series),
                "Stored as": str(series.dtype),
                "Missing": missing,
                "Missing %": round(missing / total * 100, 2),
                "Unique values": _safe_nunique(series),
                "Example": example,
            }
        )
    return pd.DataFrame(rows)


def missing_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Only the columns that have missing values, worst first."""
    profile = column_profile(df)[["Column", "Type", "Missing", "Missing %"]]
    return profile[profile["Missing"] > 0].sort_values("Missing", ascending=False).reset_index(drop=True)


def _numbers_stored_as_text(df: pd.DataFrame, sample_size: int = 300) -> list[str]:
    found = []
    for column in categorical_columns(df):
        sample = df[column].dropna().head(sample_size).astype(str).str.replace(",", "", regex=False)
        if len(sample) >= 3 and pd.to_numeric(sample, errors="coerce").notna().mean() >= 0.9:
            found.append(column)
    return found


def _has_stray_spaces(series: pd.Series) -> bool:
    sample = series.dropna().head(500).astype(str)
    return bool((sample != sample.str.strip()).any())


def quality_issues(df: pd.DataFrame) -> list[tuple[str, str]]:
    """Rule-based data-quality checks. Returns (level, message) pairs; level is warning, info or success."""
    issues: list[tuple[str, str]] = []
    total = max(len(df), 1)

    duplicates = _safe_duplicates(df)
    if duplicates:
        issues.append(("warning", f"{duplicates:,} duplicate rows ({duplicates / total * 100:.1f}%). They can inflate totals."))

    mostly_empty = [c for c in df.columns if df[c].isna().mean() > 0.3]
    if mostly_empty:
        issues.append(("warning", f"More than 30% of values are missing in: {', '.join(map(str, mostly_empty))}."))
    some_missing = [c for c in df.columns if 0 < df[c].isna().mean() <= 0.3]
    if some_missing:
        issues.append(("info", f"{len(some_missing)} column(s) have some missing values: {', '.join(map(str, some_missing[:8]))}."))

    constant = [c for c in df.columns if len(df) > 1 and _safe_nunique(df[c]) <= 1]
    if constant:
        issues.append(("info", f"Columns with a single value (no analytical use): {', '.join(map(str, constant))}."))

    if len(df) > 20:
        id_like = [c for c in categorical_columns(df) if _safe_nunique(df[c]) / total > 0.95]
        if id_like:
            issues.append(("info", f"Likely identifier columns (almost every value is unique): {', '.join(map(str, id_like))}."))

    dates_as_text = date_like_text_columns(df)
    if dates_as_text:
        issues.append(("info", f"Dates stored as text: {', '.join(map(str, dates_as_text))}. Convert them in Data Cleaning for exact date handling."))

    numbers_as_text = _numbers_stored_as_text(df)
    if numbers_as_text:
        issues.append(("warning", f"Numbers stored as text: {', '.join(map(str, numbers_as_text))}. Convert them in Data Cleaning."))

    spaced = [c for c in categorical_columns(df) if _has_stray_spaces(df[c])]
    if spaced:
        issues.append(("info", f"Leading or trailing spaces found in: {', '.join(map(str, spaced))}."))

    return issues or [("success", "No obvious quality problems were found.")]
