"""Sales and customer analysis. Column roles are detected from column names and can be overridden."""

from __future__ import annotations

import pandas as pd

from utils.columns import all_date_columns, is_numeric, numeric_columns, parse_dates

ROLES = ["date", "revenue", "profit", "quantity", "order_id", "customer", "product", "category", "region"]

ROLE_LABELS = {
    "date": "Date",
    "revenue": "Revenue / sales amount",
    "profit": "Profit",
    "quantity": "Quantity",
    "order_id": "Order ID",
    "customer": "Customer",
    "product": "Product",
    "category": "Category",
    "region": "Region",
}

ROLE_KEYWORDS = {
    "date": ["order_date", "date", "time", "created", "timestamp", "day", "month"],
    "revenue": ["revenue", "sales", "amount", "total", "turnover", "gmv"],
    "profit": ["profit", "margin"],
    "quantity": ["quantity", "qty", "units", "volume"],
    "order_id": ["order_id", "invoice", "transaction", "receipt", "order"],
    "customer": ["customer", "client", "buyer", "user", "member", "account"],
    "product": ["product", "item", "sku"],
    "category": ["category", "segment", "department"],
    "region": ["region", "country", "state", "city", "area", "zone", "market"],
}
NUMERIC_ROLES = {"revenue", "profit", "quantity"}
TEXT_ONLY_ROLES = {"category", "region"}


def detect_roles(df: pd.DataFrame) -> dict[str, str | None]:
    """Guess which column plays which business role. Unknown roles are None."""
    roles: dict[str, str | None] = {role: None for role in ROLES}
    used: set[str] = set()
    date_candidates = all_date_columns(df)
    numeric = set(numeric_columns(df))

    for role in ROLES:
        if role == "date":
            candidates = date_candidates
        elif role in NUMERIC_ROLES:
            candidates = [c for c in df.columns if c in numeric]
        elif role in TEXT_ONLY_ROLES:
            candidates = [c for c in df.columns if c not in numeric and c not in date_candidates]
        else:
            candidates = [c for c in df.columns if c not in date_candidates]
        candidates = [c for c in candidates if c not in used]

        for keyword in ROLE_KEYWORDS[role]:
            match = next((c for c in candidates if keyword in str(c).lower()), None)
            if match is not None:
                roles[role] = match
                used.add(match)
                break
        if roles[role] is None and role == "date" and len(candidates) == 1:
            roles[role] = candidates[0]
            used.add(candidates[0])
    return roles


def sales_summary(df: pd.DataFrame, roles: dict) -> dict:
    """Headline sales numbers. Keys are only present when the needed columns exist."""
    summary: dict = {}
    revenue, profit, quantity = roles.get("revenue"), roles.get("profit"), roles.get("quantity")
    order_col, date_col = roles.get("order_id"), roles.get("date")

    summary["orders"] = int(df[order_col].nunique()) if order_col else int(len(df))
    if revenue:
        total = float(pd.to_numeric(df[revenue], errors="coerce").sum())
        summary["revenue_total"] = total
        summary["avg_order_value"] = total / summary["orders"] if summary["orders"] else 0.0
    if quantity:
        summary["quantity_total"] = float(pd.to_numeric(df[quantity], errors="coerce").sum())
    if profit:
        summary["profit_total"] = float(pd.to_numeric(df[profit], errors="coerce").sum())
        if revenue and summary.get("revenue_total"):
            summary["profit_margin_pct"] = summary["profit_total"] / summary["revenue_total"] * 100
    if date_col:
        dates = parse_dates(df[date_col]).dropna()
        if not dates.empty:
            summary["period_start"], summary["period_end"] = dates.min(), dates.max()
    return summary


def top_n(df: pd.DataFrame, group_col: str, value_col: str | None, n: int = 10, agg: str = "sum") -> pd.DataFrame:
    """Top groups by a value. With no value column, groups are ranked by row count."""
    if value_col is None:
        grouped = df.groupby(group_col).size().rename("value")
        agg = "sum"
    else:
        grouped = pd.to_numeric(df[value_col], errors="coerce").groupby(df[group_col]).agg(agg).rename("value")
    table = grouped.sort_values(ascending=False).head(n).reset_index()
    table.columns = [group_col, "value"]
    if agg == "sum":
        total = float(grouped.sum())
        table["share_pct"] = (table["value"] / total * 100).round(2) if total else 0.0
    return table


def customer_analysis(df: pd.DataFrame, roles: dict) -> dict | None:
    """Customer value, repeat behaviour and revenue concentration. Needs a customer column."""
    customer, revenue, order_col = roles.get("customer"), roles.get("revenue"), roles.get("order_id")
    if not customer:
        return None
    frame = pd.DataFrame({"customer": df[customer]})
    frame["orders"] = df[order_col] if order_col else 1
    frame["revenue"] = pd.to_numeric(df[revenue], errors="coerce") if revenue else 1.0
    frame = frame.dropna(subset=["customer"])
    if frame.empty:
        return None

    grouped = frame.groupby("customer").agg(orders=("orders", "nunique" if order_col else "sum"), revenue=("revenue", "sum"))
    grouped = grouped.sort_values("revenue", ascending=False)
    count = len(grouped)
    rank_share = grouped["revenue"].rank(ascending=False, method="first") / count
    grouped["tier"] = pd.cut(rank_share, bins=[0, 0.2, 0.5, 1.0], labels=["High value (top 20%)", "Medium (next 30%)", "Low (bottom 50%)"])

    total = float(grouped["revenue"].sum())
    top_count = max(int(round(count * 0.2)), 1)
    tiers = (
        grouped.groupby("tier", observed=True)
        .agg(customers=("revenue", "size"), revenue=("revenue", "sum"))
        .reset_index()
    )
    tiers["share_pct"] = (tiers["revenue"] / total * 100).round(1) if total else 0.0
    return {
        "customers": count,
        "repeat_rate_pct": float((grouped["orders"] >= 2).mean() * 100),
        "top20_share_pct": float(grouped["revenue"].head(top_count).sum() / total * 100) if total else 0.0,
        "avg_revenue_per_customer": total / count,
        "uses_revenue": bool(revenue),
        "uses_order_id": bool(order_col),
        "table": grouped.reset_index(),
        "tiers": tiers,
    }
