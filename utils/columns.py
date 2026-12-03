"""Column-type helpers that work across pandas versions.

Uploaded CSV dates arrive as plain text, so this module can also recognise
"date-like" text columns and parse them when an analysis needs real dates.
"""

from __future__ import annotations

import re
import warnings

import pandas as pd
from pandas.api import types as pdt

_DATE_PATTERN = re.compile(
    r"^\s*(\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}|\d{1,2}[ -][A-Za-z]{3,9}[ -,]+\d{2,4}|[A-Za-z]{3,9}\.? \d{1,2},? \d{4})"
)


def is_numeric(series: pd.Series) -> bool:
    return pdt.is_numeric_dtype(series) and not pdt.is_bool_dtype(series)


def is_datetime(series: pd.Series) -> bool:
    return pdt.is_datetime64_any_dtype(series)


def numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if is_numeric(df[c])]


def datetime_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if is_datetime(df[c])]


def categorical_columns(df: pd.DataFrame) -> list[str]:
    """Everything that is neither a number nor a date (text, yes/no, categories)."""
    return [c for c in df.columns if not is_numeric(df[c]) and not is_datetime(df[c])]


def parse_dates(series: pd.Series) -> pd.Series:
    """Return a datetime Series; values that are not dates become NaT."""
    if is_datetime(series):
        return series
    if is_numeric(series):
        return pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(series, errors="coerce", format="mixed", utc=True)
    return parsed.dt.tz_localize(None)


def date_like_text_columns(df: pd.DataFrame, sample_size: int = 300, threshold: float = 0.9) -> list[str]:
    """Text columns whose values look like dates (for example '2024-03-15')."""
    found = []
    for column in categorical_columns(df):
        sample = df[column].dropna().head(sample_size)
        if len(sample) < 3:
            continue
        text = sample.astype(str)
        if text.map(lambda value: bool(_DATE_PATTERN.match(value))).mean() < threshold:
            continue
        if parse_dates(text).notna().mean() >= threshold:
            found.append(column)
    return found


def all_date_columns(df: pd.DataFrame) -> list[str]:
    """Real datetime columns plus text columns that look like dates."""
    return datetime_columns(df) + date_like_text_columns(df)
