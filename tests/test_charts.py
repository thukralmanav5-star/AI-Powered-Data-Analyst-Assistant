import pandas as pd
import pytest

from components import charts


@pytest.mark.parametrize("frame_name", ["sales", "sales_from_csv"])
def test_every_chart_type_builds(frame_name, request):
    df = request.getfixturevalue(frame_name)
    assert charts.bar_chart(df, "category", "revenue", "Sum", "region", 5)
    assert charts.bar_chart(df, "category", None, "Count", None, 5, True)
    assert charts.line_chart(df, "order_date", "revenue", "Month", "Sum")
    assert charts.line_chart(df, "order_date", "revenue", "Quarter", "Average", "region")
    assert charts.scatter_chart(df, "quantity", "revenue", "category")
    assert charts.histogram_chart(df, "revenue", 20)
    assert charts.box_chart(df, "revenue", "category")
    assert charts.pie_chart(df, "region", "revenue", "Sum", 5)
    corr = df[["quantity", "revenue", "profit"]].corr()
    assert charts.correlation_heatmap(corr)


def test_invalid_combinations_give_helpful_errors(sales):
    with pytest.raises(charts.ChartError):
        charts.scatter_chart(sales, "category", "revenue")
    with pytest.raises(charts.ChartError):
        charts.histogram_chart(sales, "category")
    with pytest.raises(charts.ChartError):
        charts.bar_chart(sales, "category", "region", "Sum")
    with pytest.raises(charts.ChartError):
        charts.line_chart(sales, "region", "revenue")


def test_trend_figure_marks_anomalies():
    from utils.trends import detect_anomalies

    ts = pd.DataFrame({"period": pd.date_range("2024-01-01", periods=20, freq="MS"), "value": [100.0] * 9 + [900.0] + [100.0] * 10})
    ts.loc[::2, "value"] += 3
    fig = charts.trend_figure(detect_anomalies(ts), "t")
    assert any(trace.name == "Unusual" for trace in fig.data)
