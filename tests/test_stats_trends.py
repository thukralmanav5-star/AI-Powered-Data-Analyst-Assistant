import numpy as np
import pandas as pd

from utils.stats import correlation_matrix, describe_categorical, describe_numeric, iqr_bounds, outlier_summary, top_correlations, value_counts_table
from utils.trends import aggregate_time_series, detect_anomalies, linear_trend, period_change


def test_describe_numeric_and_categorical(sales):
    numeric = describe_numeric(sales)
    assert {"column", "mean", "skew", "missing"} <= set(numeric.columns)
    assert "revenue" in set(numeric["column"])
    categories = describe_categorical(sales)
    assert "category" in set(categories["column"])


def test_correlation_and_top_pairs(sales):
    corr = correlation_matrix(sales)
    assert corr.loc["revenue", "revenue"] == 1
    pairs = top_correlations(corr, 3)
    assert len(pairs) == 3 and abs(pairs.iloc[0]["correlation"]) >= abs(pairs.iloc[-1]["correlation"])
    assert correlation_matrix(pd.DataFrame({"a": [1, 2, 3]})) is None


def test_iqr_outliers(sales):
    lower, upper = iqr_bounds(pd.Series([1, 2, 3, 4, 100]))
    assert upper < 100
    summary = outlier_summary(sales)
    assert summary.loc[summary["column"] == "quantity", "outliers"].iloc[0] >= 4


def test_value_counts_table():
    table = value_counts_table(pd.Series(["a", "a", "b", None]))
    assert table.iloc[0]["value"] == "a" and table.iloc[0]["count"] == 2


def test_time_series_aggregation(sales, sales_from_csv):
    for frame in (sales, sales_from_csv):  # real dates and dates stored as text
        ts = aggregate_time_series(frame, "order_date", "revenue", "Month", "Sum")
        assert len(ts) == 24
        assert abs(ts["value"].sum() - frame["revenue"].sum()) < 1e-6


def test_time_series_without_dates_raises():
    frame = pd.DataFrame({"d": ["x", "y"], "v": [1, 2]})
    try:
        aggregate_time_series(frame, "d", "v")
    except ValueError as exc:
        assert "No valid dates" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_trend_direction():
    up = pd.DataFrame({"period": pd.date_range("2024-01-01", periods=12, freq="MS"), "value": np.arange(12) * 10 + 100.0})
    assert linear_trend(up)["direction"] == "increasing"
    down = up.assign(value=up["value"].iloc[::-1].to_numpy())
    assert linear_trend(down)["direction"] == "decreasing"
    flat = up.assign(value=100.0)
    assert linear_trend(flat)["direction"] == "stable"
    assert linear_trend(up.head(2)) is None
    assert period_change(up)["pct"] > 0


def test_anomaly_detection_finds_a_spike():
    values = np.full(24, 100.0) + np.random.default_rng(1).normal(0, 2, 24)
    values[15] = 400
    ts = pd.DataFrame({"period": pd.date_range("2024-01-01", periods=24, freq="MS"), "value": values})
    flagged = detect_anomalies(ts)
    assert flagged["is_anomaly"].sum() == 1 and bool(flagged.loc[15, "is_anomaly"])


def test_anomaly_detection_handles_short_and_constant_series():
    short = pd.DataFrame({"period": pd.date_range("2024-01-01", periods=4, freq="MS"), "value": [1.0, 2, 3, 4]})
    assert not detect_anomalies(short)["is_anomaly"].any()
    constant = pd.DataFrame({"period": pd.date_range("2024-01-01", periods=12, freq="MS"), "value": 5.0})
    assert not detect_anomalies(constant)["is_anomaly"].any()
