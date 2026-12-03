from utils.sample_data import build_sales_sample


def test_sample_has_expected_shape_and_columns():
    df = build_sales_sample()
    assert len(df) > 1000
    for column in ["order_id", "order_date", "customer_id", "category", "revenue", "profit"]:
        assert column in df.columns


def test_sample_contains_realistic_mess():
    df = build_sales_sample()
    assert df.isna().sum().sum() > 0
    assert df.duplicated().sum() > 0


def test_sample_is_reproducible():
    assert build_sales_sample().equals(build_sales_sample())
