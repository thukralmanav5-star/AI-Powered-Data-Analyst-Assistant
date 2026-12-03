import io

import pandas as pd
from openpyxl import load_workbook

from utils.business_metrics import detect_roles
from utils.exporter import build_excel_report, build_html_report, dataset_to_csv_bytes, neutralize_formulas
from utils.insights import Insight, generate_insights
from utils.static_charts import correlation_heatmap_png, histograms_png, missing_values_chart


def test_formula_injection_is_neutralised():
    df = pd.DataFrame({"note": ["=SUM(A1:A9)", "@cmd", "+1+1", "-5", "normal", None]})
    safe = neutralize_formulas(df)
    assert safe["note"].tolist()[:3] == ["'=SUM(A1:A9)", "'@cmd", "'+1+1"]
    assert safe["note"].tolist()[3:5] == ["-5", "normal"]  # plain negative numbers stay untouched
    assert pd.isna(safe["note"].iloc[5])
    assert df["note"].iloc[0] == "=SUM(A1:A9)"  # original unchanged
    assert b"'=SUM" in dataset_to_csv_bytes(df)


def test_excel_report_opens_and_has_expected_sheets(sales):
    insights = generate_insights(sales, detect_roles(sales))
    data = build_excel_report(sales, "sales.csv", [{"step": 1, "action": "test"}], insights)
    workbook = load_workbook(io.BytesIO(data))
    assert {"Summary", "Column profile", "Numeric statistics", "Missing values", "Cleaning log", "Insights", "Data"} <= set(workbook.sheetnames)
    assert workbook["Data"].max_row == len(sales) + 1
    assert workbook["Data"]["A1"].font.bold


def test_excel_report_never_stores_a_formula_from_data():
    df = pd.DataFrame({"x": ["=1+1", "ok"], "y": [1, 2]})
    sheet = load_workbook(io.BytesIO(build_excel_report(df, "t.csv")))["Data"]
    assert sheet["A2"].data_type != "f"


def test_excel_without_data_sheet(sales):
    workbook = load_workbook(io.BytesIO(build_excel_report(sales, "s.csv", include_data=False)))
    assert "Data" not in workbook.sheetnames


def test_html_report_is_self_contained_and_escaped(sales):
    df = pd.DataFrame({"<script>alert(1)</script>": ["<b>x</b>", "y", "z"], "n": [1, 2, 3]})
    page = build_html_report(df, "<img src=x onerror=alert(1)>.csv", insights=[Insight("<i>t</i>", "<b>text</b>", "info")])
    assert "<script>alert(1)" not in page and "<img src=x" not in page and "<b>x</b>" not in page
    assert "&lt;script&gt;" in page
    full = build_html_report(sales, "sales.csv", insights=generate_insights(sales, detect_roles(sales)))
    assert full.count("data:image/png;base64,") == 3 and "http" not in full.split("<style>")[0]


def test_static_charts_return_png_data_uris(sales):
    for uri in (missing_values_chart(sales), correlation_heatmap_png(sales), histograms_png(sales)):
        assert uri.startswith("data:image/png;base64,") and len(uri) > 1000
    assert missing_values_chart(pd.DataFrame({"a": [1, 2]})) is None
    assert correlation_heatmap_png(pd.DataFrame({"a": [1, 2]})) is None
