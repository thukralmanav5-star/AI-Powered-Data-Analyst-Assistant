"""Data-cleaning operations.

Every function takes a DataFrame and returns (new_dataframe, message). The input
is never modified, so the app can offer Undo. Invalid requests raise CleaningError
with a message that is safe to show to the user.
"""

from __future__ import annotations

import numpy as np
import pandas as pd

from utils.columns import is_numeric, parse_dates
from utils.stats import iqr_bounds


class CleaningError(ValueError):
    """A cleaning request that cannot be carried out."""


def _require_columns(df: pd.DataFrame, columns: list[str]) -> None:
    missing = [c for c in columns if c not in df.columns]
    if missing:
        raise CleaningError(f"Column(s) not found: {', '.join(map(str, missing))}.")


def drop_duplicates(df: pd.DataFrame, subset: list[str] | None = None, keep: str = "first") -> tuple[pd.DataFrame, str]:
    if keep not in ("first", "last"):
        raise CleaningError("Keep must be 'first' or 'last'.")
    subset = subset or None
    if subset:
        _require_columns(df, subset)
    result = df.drop_duplicates(subset=subset, keep=keep).reset_index(drop=True)
    removed = len(df) - len(result)
    if removed == 0:
        raise CleaningError("No duplicate rows were found.")
    scope = f"based on {', '.join(map(str, subset))}" if subset else "across all columns"
    return result, f"Removed {removed:,} duplicate rows ({scope})."


def drop_missing_rows(df: pd.DataFrame, columns: list[str] | None = None) -> tuple[pd.DataFrame, str]:
    columns = columns or list(df.columns)
    _require_columns(df, columns)
    result = df.dropna(subset=columns).reset_index(drop=True)
    removed = len(df) - len(result)
    if removed == 0:
        raise CleaningError("There are no rows with missing values in the selected columns.")
    return result, f"Removed {removed:,} rows with missing values in {len(columns)} column(s)."


def drop_columns(df: pd.DataFrame, columns: list[str]) -> tuple[pd.DataFrame, str]:
    if not columns:
        raise CleaningError("Choose at least one column to remove.")
    _require_columns(df, columns)
    if len(columns) >= df.shape[1]:
        raise CleaningError("You cannot remove every column.")
    return df.drop(columns=columns), f"Removed column(s): {', '.join(map(str, columns))}."


def fill_missing(df: pd.DataFrame, column: str, method: str, value: str | None = None) -> tuple[pd.DataFrame, str]:
    """method: mean, median, mode or constant."""
    _require_columns(df, [column])
    series = df[column]
    count = int(series.isna().sum())
    if count == 0:
        raise CleaningError(f"'{column}' has no missing values.")

    if method in ("mean", "median"):
        if not is_numeric(series):
            raise CleaningError(f"Mean and median only work on number columns, and '{column}' is not one.")
        fill_value = series.mean() if method == "mean" else series.median()
        label = f"the {method} ({fill_value:,.4g})"
    elif method == "mode":
        modes = series.mode(dropna=True)
        if modes.empty:
            raise CleaningError(f"'{column}' has no most-common value to use.")
        fill_value = modes.iloc[0]
        label = f"the most common value ({fill_value})"
    elif method == "constant":
        if value is None or str(value).strip() == "":
            raise CleaningError("Enter the value to fill with.")
        if is_numeric(series):
            try:
                fill_value = float(value)
            except ValueError as exc:
                raise CleaningError(f"'{column}' is a number column, so the fill value must be a number.") from exc
        else:
            fill_value = str(value)
        label = f"the value {value}"
    else:
        raise CleaningError("Unknown fill method.")

    result = df.copy()
    result[column] = series.fillna(fill_value)
    return result, f"Filled {count:,} missing values in '{column}' with {label}."


def convert_type(df: pd.DataFrame, column: str, target: str) -> tuple[pd.DataFrame, str]:
    """target: number, text or datetime. Values that cannot be converted become missing."""
    _require_columns(df, [column])
    series = df[column]
    before_missing = int(series.isna().sum())
    result = df.copy()

    if target == "number":
        cleaned = series.astype(str).str.replace(",", "", regex=False).str.strip() if not is_numeric(series) else series
        converted = pd.to_numeric(cleaned, errors="coerce")
        converted = converted.where(series.notna())
    elif target == "datetime":
        converted = parse_dates(series)
    elif target == "text":
        converted = series.astype(str).where(series.notna(), np.nan)
    else:
        raise CleaningError("Unknown target type.")

    failed = int(converted.isna().sum()) - before_missing
    result[column] = converted
    note = f" {failed:,} value(s) could not be converted and are now missing." if failed > 0 else ""
    return result, f"Converted '{column}' to {target}.{note}"


def trim_text(df: pd.DataFrame, columns: list[str]) -> tuple[pd.DataFrame, str]:
    if not columns:
        raise CleaningError("Choose at least one text column.")
    _require_columns(df, columns)
    result = df.copy()
    changed = 0
    for column in columns:
        series = result[column]
        mask = series.notna()
        trimmed = series[mask].astype(str).str.strip()
        changed += int((trimmed != series[mask].astype(str)).sum())
        result[column] = series.where(~mask, trimmed.reindex(series.index))
    if changed == 0:
        raise CleaningError("No leading or trailing spaces were found.")
    return result, f"Trimmed spaces in {changed:,} value(s) across {len(columns)} column(s)."


def change_text_case(df: pd.DataFrame, column: str, case: str) -> tuple[pd.DataFrame, str]:
    _require_columns(df, [column])
    if case not in ("lower", "upper", "title"):
        raise CleaningError("Case must be lower, upper or title.")
    if is_numeric(df[column]):
        raise CleaningError(f"'{column}' is a number column.")
    result = df.copy()
    series = result[column]
    mask = series.notna()
    converted = getattr(series[mask].astype(str).str, case)()
    result[column] = series.where(~mask, converted.reindex(series.index))
    return result, f"Changed '{column}' to {case} case."


def handle_outliers(df: pd.DataFrame, column: str, action: str, k: float = 1.5) -> tuple[pd.DataFrame, str]:
    """action: remove (drop the rows) or cap (limit values to the IQR fences)."""
    _require_columns(df, [column])
    series = df[column]
    if not is_numeric(series):
        raise CleaningError(f"'{column}' is not a number column.")
    lower, upper = iqr_bounds(series, k)
    mask = (series < lower) | (series > upper)
    count = int(mask.sum())
    if count == 0:
        raise CleaningError(f"No outliers were found in '{column}'.")
    if action == "remove":
        return df.loc[~mask].reset_index(drop=True), f"Removed {count:,} outlier rows based on '{column}'."
    if action == "cap":
        result = df.copy()
        result[column] = series.clip(lower, upper)
        return result, f"Capped {count:,} outlier values in '{column}' to between {lower:,.4g} and {upper:,.4g}."
    raise CleaningError("Action must be remove or cap.")
