"""Time-series helpers: aggregation, trend direction and anomaly detection."""

from __future__ import annotations

import numpy as np
import pandas as pd

from utils.columns import parse_dates

FREQUENCIES = {"Day": "D", "Week": "W", "Month": "MS", "Quarter": "QS", "Year": "YS"}
AGGREGATIONS = {"Sum": "sum", "Average": "mean", "Median": "median", "Count": "count", "Min": "min", "Max": "max"}


def aggregate_time_series(
    df: pd.DataFrame,
    date_col: str,
    value_col: str | None,
    freq_label: str = "Month",
    agg_label: str = "Sum",
) -> pd.DataFrame:
    """Group a value by time period. Returns columns: period, value."""
    if freq_label not in FREQUENCIES or agg_label not in AGGREGATIONS:
        raise ValueError("Unknown frequency or aggregation.")
    frame = pd.DataFrame({"period": parse_dates(df[date_col])})
    if value_col is None:
        frame["value"] = 1
        agg = "sum"
    else:
        frame["value"] = pd.to_numeric(df[value_col], errors="coerce")
        agg = AGGREGATIONS[agg_label]
    frame = frame.dropna(subset=["period"])
    if frame.empty:
        raise ValueError(f"No valid dates were found in '{date_col}'.")
    grouped = frame.groupby(pd.Grouper(key="period", freq=FREQUENCIES[freq_label])).agg(value=("value", agg))
    return grouped.reset_index()


def linear_trend(ts: pd.DataFrame) -> dict | None:
    """Fit a straight line to the series. Returns None if there are fewer than 3 points."""
    values = ts["value"].to_numpy(dtype=float)
    if len(values) < 3 or np.isnan(values).all():
        return None
    x = np.arange(len(values))
    valid = ~np.isnan(values)
    slope, intercept = np.polyfit(x[valid], values[valid], 1)
    fitted = slope * x + intercept
    ss_res = float(np.sum((values[valid] - fitted[valid]) ** 2))
    ss_tot = float(np.sum((values[valid] - values[valid].mean()) ** 2))
    r2 = 1 - ss_res / ss_tot if ss_tot else 0.0
    mean = float(np.nanmean(values))
    total_change = slope * (len(values) - 1)
    relative = total_change / abs(mean) if mean else 0.0
    direction = "increasing" if relative > 0.05 else "decreasing" if relative < -0.05 else "stable"
    return {"slope": float(slope), "r2": r2, "relative_change": relative, "direction": direction, "fitted": fitted}


def period_change(ts: pd.DataFrame) -> dict | None:
    """Change between the last two periods."""
    if len(ts) < 2:
        return None
    last, previous = float(ts["value"].iloc[-1]), float(ts["value"].iloc[-2])
    pct = (last - previous) / abs(previous) * 100 if previous else None
    return {"last_period": ts["period"].iloc[-1], "last": last, "previous": previous, "pct": pct}


def detect_anomalies(ts: pd.DataFrame, threshold: float = 3.5) -> pd.DataFrame:
    """Flag unusual periods.

    Method: remove the straight-line trend, then use the robust modified z-score
    (median and MAD) on what is left. Values scoring above the threshold are flagged.
    """
    result = ts.copy()
    result["expected"] = np.nan
    result["score"] = 0.0
    result["is_anomaly"] = False
    values = result["value"].to_numpy(dtype=float)
    if len(values) < 8 or np.isnan(values).all():
        return result
    x = np.arange(len(values))
    valid = ~np.isnan(values)
    slope, intercept = np.polyfit(x[valid], values[valid], 1)
    expected = slope * x + intercept
    residual = values - expected
    median = np.nanmedian(residual)
    mad = np.nanmedian(np.abs(residual - median))
    result["expected"] = expected
    if mad == 0:
        return result
    score = 0.6745 * (residual - median) / mad
    result["score"] = np.nan_to_num(score)
    result["is_anomaly"] = np.abs(result["score"]) > threshold
    return result
