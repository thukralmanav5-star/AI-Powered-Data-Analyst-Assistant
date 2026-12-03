"""Statistical summaries: descriptive stats, correlations and outliers."""

from __future__ import annotations

import numpy as np
import pandas as pd

from utils.columns import categorical_columns, is_numeric, numeric_columns


def describe_numeric(df: pd.DataFrame) -> pd.DataFrame:
    columns = numeric_columns(df)
    if not columns:
        return pd.DataFrame()
    with np.errstate(all="ignore"):  # columns containing infinity would otherwise print warnings
        summary = df[columns].describe().T
        summary["missing"] = df[columns].isna().sum()
        summary["skew"] = df[columns].skew()
    summary.index.name = "column"
    return summary.reset_index()


def describe_categorical(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for column in categorical_columns(df):
        counts = df[column].dropna().astype(str).value_counts()
        total = int(counts.sum())
        rows.append(
            {
                "column": column,
                "unique": int(len(counts)),
                "most common": counts.index[0] if total else "",
                "times": int(counts.iloc[0]) if total else 0,
                "share %": round(counts.iloc[0] / total * 100, 1) if total else 0.0,
                "missing": int(df[column].isna().sum()),
            }
        )
    return pd.DataFrame(rows)


def correlation_matrix(df: pd.DataFrame, method: str = "pearson") -> pd.DataFrame | None:
    """Correlation between numeric columns, or None if there are fewer than two."""
    columns = [c for c in numeric_columns(df) if df[c].nunique(dropna=True) > 1]
    if len(columns) < 2:
        return None
    return df[columns].corr(method=method)


def top_correlations(corr: pd.DataFrame, n: int = 5) -> pd.DataFrame:
    """The strongest pairs (positive or negative), each pair listed once."""
    if corr is None or corr.empty:
        return pd.DataFrame(columns=["column A", "column B", "correlation"])
    upper = corr.where(np.triu(np.ones(corr.shape, dtype=bool), k=1))
    pairs = upper.stack().reset_index()
    pairs.columns = ["column A", "column B", "correlation"]
    pairs = pairs.reindex(pairs["correlation"].abs().sort_values(ascending=False).index)
    return pairs.head(n).round(3).reset_index(drop=True)


def iqr_bounds(series: pd.Series, k: float = 1.5) -> tuple[float, float]:
    """Outlier fences using the interquartile range (IQR) rule."""
    clean = series.dropna()
    q1, q3 = clean.quantile(0.25), clean.quantile(0.75)
    spread = q3 - q1
    return float(q1 - k * spread), float(q3 + k * spread)


def outlier_mask(series: pd.Series, k: float = 1.5) -> pd.Series:
    lower, upper = iqr_bounds(series, k)
    return (series < lower) | (series > upper)


def outlier_summary(df: pd.DataFrame, k: float = 1.5) -> pd.DataFrame:
    rows = []
    for column in numeric_columns(df):
        series = df[column]
        if series.dropna().empty:
            continue
        lower, upper = iqr_bounds(series, k)
        count = int(outlier_mask(series, k).sum())
        rows.append(
            {
                "column": column,
                "outliers": count,
                "outliers %": round(count / max(series.notna().sum(), 1) * 100, 2),
                "lower fence": round(lower, 4),
                "upper fence": round(upper, 4),
                "min": series.min(),
                "max": series.max(),
            }
        )
    return pd.DataFrame(rows)


def value_counts_table(series: pd.Series, top: int = 15) -> pd.DataFrame:
    counts = series.dropna().astype(str).value_counts()
    table = counts.head(top).rename_axis("value").reset_index(name="count")
    table["percent"] = (table["count"] / max(int(counts.sum()), 1) * 100).round(2)
    return table


def is_numeric_series(series: pd.Series) -> bool:
    return is_numeric(series)
