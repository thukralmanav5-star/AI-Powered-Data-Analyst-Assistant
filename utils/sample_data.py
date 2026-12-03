"""Built-in demo dataset so anyone can try the app without their own file.

Run `python -m utils.sample_data` from the project root to also save it as
sample_data/sales_sample.csv (handy for testing the Upload page).

The data is synthetic and deliberately imperfect: it contains a few missing
values, duplicate rows and some unusually large orders, so later phases
(cleaning, anomaly detection) have something real to find.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

CATALOG = [
    ("Electronics", "Wireless Earbuds", 59.0),
    ("Electronics", "Smart Watch", 149.0),
    ("Electronics", "Bluetooth Speaker", 79.0),
    ("Home & Kitchen", "Air Fryer", 99.0),
    ("Home & Kitchen", "Coffee Maker", 69.0),
    ("Home & Kitchen", "Cookware Set", 119.0),
    ("Fashion", "Running Shoes", 89.0),
    ("Fashion", "Denim Jacket", 74.0),
    ("Fashion", "Backpack", 49.0),
    ("Beauty", "Skincare Kit", 54.0),
    ("Beauty", "Hair Dryer", 64.0),
    ("Sports", "Yoga Mat", 29.0),
    ("Sports", "Dumbbell Set", 84.0),
]
REGIONS = ["North", "South", "East", "West", "Central"]
CHANNELS = ["Online", "Retail Store", "Marketplace"]


def build_sales_sample(rows: int = 2000, seed: int = 42) -> pd.DataFrame:
    """Create a reproducible synthetic sales dataset."""
    rng = np.random.default_rng(seed)

    # Dates: sales grow over two years and peak in November/December.
    days = pd.date_range("2024-01-01", "2025-12-31", freq="D")
    weights = np.linspace(1.0, 1.8, len(days)) * np.where(days.month.isin([11, 12]), 1.6, 1.0)
    weights = weights / weights.sum()
    order_dates = pd.DatetimeIndex(rng.choice(days.values, size=rows, p=weights)).sort_values()

    # Customers: a few buy often, many buy rarely.
    n_customers = 350
    cust_weights = 1 / np.arange(1, n_customers + 1) ** 0.5
    cust_weights = cust_weights / cust_weights.sum()
    customer_numbers = rng.choice(n_customers, size=rows, p=cust_weights) + 1

    # Products and prices.
    product_idx = rng.integers(0, len(CATALOG), size=rows)
    category = [CATALOG[i][0] for i in product_idx]
    product = [CATALOG[i][1] for i in product_idx]
    base_price = np.array([CATALOG[i][2] for i in product_idx])
    unit_price = np.round(base_price * rng.uniform(0.92, 1.08, rows), 2)

    quantity = rng.choice([1, 2, 3, 4, 5], size=rows, p=[0.55, 0.25, 0.10, 0.06, 0.04])
    outliers = rng.choice(rows, size=4, replace=False)  # a few unusually large orders
    quantity[outliers] = rng.integers(40, 60, size=4)

    discount = rng.choice([0.0, 0.05, 0.10, 0.15, 0.20], size=rows, p=[0.5, 0.2, 0.15, 0.1, 0.05])
    revenue = np.round(quantity * unit_price * (1 - discount), 2)
    profit = np.round(revenue * (1 - rng.uniform(0.55, 0.75, rows)), 2)

    df = pd.DataFrame(
        {
            "order_id": [f"ORD-{i:05d}" for i in range(1, rows + 1)],
            "order_date": order_dates,
            "customer_id": [f"C{n:04d}" for n in customer_numbers],
            "category": category,
            "product": product,
            "region": rng.choice(REGIONS, size=rows),
            "sales_channel": rng.choice(CHANNELS, size=rows, p=[0.5, 0.3, 0.2]),
            "quantity": quantity,
            "unit_price": unit_price,
            "discount": discount,
            "revenue": revenue,
            "profit": profit,
        }
    )

    # Make the data realistically messy.
    df.loc[rng.choice(rows, size=int(rows * 0.03), replace=False), "region"] = np.nan
    df.loc[rng.choice(rows, size=int(rows * 0.02), replace=False), "discount"] = np.nan
    duplicates = df.sample(15, random_state=seed)
    return pd.concat([df, duplicates], ignore_index=True)


if __name__ == "__main__":
    target = Path(__file__).resolve().parent.parent / "sample_data" / "sales_sample.csv"
    target.parent.mkdir(exist_ok=True)
    build_sales_sample().to_csv(target, index=False)
    print(f"Saved sample dataset to {target}")
