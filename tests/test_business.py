import pandas as pd

from utils.business_metrics import customer_analysis, detect_roles, sales_summary, top_n
from utils.insights import generate_insights


def test_roles_detected_for_both_date_representations(sales, sales_from_csv):
    for frame in (sales, sales_from_csv):
        roles = detect_roles(frame)
        assert roles["date"] == "order_date"
        assert roles["revenue"] == "revenue"
        assert roles["profit"] == "profit"
        assert roles["quantity"] == "quantity"
        assert roles["order_id"] == "order_id"
        assert roles["customer"] == "customer_id"
        assert roles["product"] == "product"
        assert roles["category"] == "category"
        assert roles["region"] == "region"


def test_roles_are_none_for_unrelated_data():
    roles = detect_roles(pd.DataFrame({"foo": [1, 2], "bar": ["a", "b"]}))
    assert all(value is None for value in roles.values())


def test_sales_summary(sales):
    roles = detect_roles(sales)
    summary = sales_summary(sales, roles)
    assert abs(summary["revenue_total"] - sales["revenue"].sum()) < 1e-6
    assert summary["orders"] == sales["order_id"].nunique()
    assert 0 < summary["profit_margin_pct"] < 100


def test_top_n_shares_add_up(sales):
    table = top_n(sales, "category", "revenue", n=10)
    assert abs(table["share_pct"].sum() - 100) < 0.1
    assert table["value"].is_monotonic_decreasing
    counted = top_n(sales, "category", None, n=3)
    assert len(counted) == 3


def test_customer_analysis(sales):
    analysis = customer_analysis(sales, detect_roles(sales))
    assert analysis["customers"] == sales["customer_id"].nunique()
    assert 0 <= analysis["repeat_rate_pct"] <= 100
    assert analysis["top20_share_pct"] > 20  # a few customers buy most often
    assert abs(analysis["tiers"]["share_pct"].sum() - 100) < 0.5
    assert customer_analysis(sales, {"customer": None}) is None


def test_insights_cover_expected_topics(sales_from_csv):
    insights = generate_insights(sales_from_csv, detect_roles(sales_from_csv))
    titles = " | ".join(i.title for i in insights)
    for expected in ("Duplicate", "Sales overview", "trending", "Customer"):
        assert expected in titles
    assert all(i.level in ("positive", "info", "warning") for i in insights)
    assert any("Unusually large" in i.title for i in insights)  # the sample contains bulk-order outliers


def test_insights_without_sales_columns_do_not_crash():
    insights = generate_insights(pd.DataFrame({"x": [1, 2, 3]}), detect_roles(pd.DataFrame({"x": [1, 2, 3]})))
    assert insights and insights[-1].title == "No revenue column detected"
