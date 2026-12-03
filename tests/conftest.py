import io

import pandas as pd
import pytest

from utils.sample_data import build_sales_sample


@pytest.fixture(scope="session")
def sales() -> pd.DataFrame:
    """Sample sales data exactly as the app holds it after the built-in loader."""
    return build_sales_sample()


@pytest.fixture(scope="session")
def sales_from_csv(sales) -> pd.DataFrame:
    """The same data after a CSV round trip, so dates arrive as text like a real upload."""
    from utils.file_loader import load_dataset

    return load_dataset(sales.to_csv(index=False).encode("utf-8"), "sales.csv")[0]
