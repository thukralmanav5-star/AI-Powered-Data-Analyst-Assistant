"""Rule-based business insights.

Every insight comes from a transparent rule applied to your data. No AI model
is involved. Each rule is skipped when the columns it needs are not available.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

import pandas as pd

from utils.business_metrics import customer_analysis, sales_summary, top_n
from utils.columns import parse_dates
from utils.profiler import profile_dataset
from utils.stats import iqr_bounds
from utils.trends import aggregate_time_series, detect_anomalies, linear_trend, period_change

logger = logging.getLogger(__name__)


@dataclass
class Insight:
    title: str
    text: str
    level: str  # "positive", "info" or "warning"


def fmt(value: float) -> str:
    """Readable number: no decimals for large values, two for small ones."""
    return f"{value:,.0f}" if abs(value) >= 100 else f"{value:,.2f}"


def choose_frequency(series_dates: pd.Series) -> str:
    span = (series_dates.max() - series_dates.min()).days
    return "Month" if span >= 90 else "Week" if span >= 21 else "Day"


def _data_quality(df, roles) -> list[Insight]:
    out = []
    profile = profile_dataset(df)
    if profile["duplicate_rows"]:
        out.append(Insight("Duplicate rows found", f"{profile['duplicate_rows']:,} rows are exact duplicates, so totals below may be overstated. Remove them in Data Cleaning for exact figures.", "warning"))
    revenue = roles.get("revenue")
    if revenue:
        missing = int(df[revenue].isna().sum())
        if missing:
            out.append(Insight("Missing revenue values", f"{missing:,} rows have no value in '{revenue}'. They are ignored in revenue totals.", "warning"))
    return out


def _overview(df, roles) -> list[Insight]:
    summary = sales_summary(df, roles)
    if "revenue_total" not in summary:
        return []
    text = f"Total '{roles['revenue']}' is {fmt(summary['revenue_total'])} across {summary['orders']:,} {'orders' if roles.get('order_id') else 'rows'}, an average of {fmt(summary['avg_order_value'])} each."
    if "profit_margin_pct" in summary:
        text += f" Overall profit margin is {summary['profit_margin_pct']:.1f}%."
    return [Insight("Sales overview", text, "info")]


def _concentration(df, roles) -> list[Insight]:
    out = []
    revenue = roles.get("revenue")
    for role in ("category", "product", "region"):
        column = roles.get(role)
        if not column or df[column].nunique() < 2:
            continue
        table = top_n(df, column, revenue, n=3)
        if table.empty or "share_pct" not in table:
            continue
        leader, share = table.iloc[0][column], float(table.iloc[0]["share_pct"])
        measure = f"'{revenue}'" if revenue else "rows"
        level = "warning" if share > 40 and df[column].nunique() > 3 else "info"
        text = f"'{leader}' leads {column} with {share:.1f}% of total {measure}."
        if level == "warning":
            text += " Results depend heavily on this one value."
        out.append(Insight(f"Top {role}: {leader}", text, level))
    return out


def _time_series(df, roles):
    date_col, revenue = roles.get("date"), roles.get("revenue")
    if not date_col or not revenue:
        return None
    dates = parse_dates(df[date_col])
    if dates.notna().sum() < 10:
        return None
    freq = choose_frequency(dates.dropna())
    return freq, aggregate_time_series(df, date_col, revenue, freq, "Sum")


def _trend(df, roles) -> list[Insight]:
    result = _time_series(df, roles)
    if result is None:
        return []
    freq, ts = result
    out = []
    trend = linear_trend(ts)
    if trend:
        words = {"increasing": ("Revenue is trending up", "positive"), "decreasing": ("Revenue is trending down", "warning"), "stable": ("Revenue is stable", "info")}
        title, level = words[trend["direction"]]
        text = f"By {freq.lower()}, the fitted trend changes by {trend['relative_change'] * 100:+.0f}% over the whole period (fit quality R² = {trend['r2']:.2f})."
        best, worst = ts.loc[ts["value"].idxmax()], ts.loc[ts["value"].idxmin()]
        text += f" Best {freq.lower()}: {best['period']:%Y-%m-%d} ({fmt(best['value'])}). Lowest: {worst['period']:%Y-%m-%d} ({fmt(worst['value'])})."
        out.append(Insight(title, text, level))
    change = period_change(ts)
    if change and change["pct"] is not None:
        out.append(Insight("Latest period change", f"The most recent {freq.lower()} ({change['last_period']:%Y-%m-%d}) is {change['pct']:+.1f}% versus the one before. The latest period may be incomplete.", "info"))
    return out


def _anomalies(df, roles) -> list[Insight]:
    out = []
    result = _time_series(df, roles)
    if result is not None:
        freq, ts = result
        flagged = detect_anomalies(ts)
        flagged = flagged[flagged["is_anomaly"]]
        if not flagged.empty:
            top = flagged.reindex(flagged["score"].abs().sort_values(ascending=False).index).head(3)
            listing = ", ".join(f"{r['period']:%Y-%m-%d} ({fmt(r['value'])})" for _, r in top.iterrows())
            out.append(Insight("Unusual periods detected", f"{len(flagged)} {freq.lower()}(s) differ strongly from the trend: {listing}.", "warning"))
    revenue = roles.get("revenue")
    if revenue:
        series = pd.to_numeric(df[revenue], errors="coerce")
        if series.dropna().size > 20:
            _, upper = iqr_bounds(series, k=3)
            count = int((series > upper).sum())
            if count:
                out.append(Insight("Unusually large transactions", f"{count:,} rows have '{revenue}' above {fmt(upper)}, far beyond the typical range. Check whether they are genuine bulk orders or errors.", "warning"))
    return out


def _customers(df, roles) -> list[Insight]:
    analysis = customer_analysis(df, roles)
    if not analysis or not analysis["uses_revenue"]:
        return []
    basis = "orders" if analysis["uses_order_id"] else "rows"
    return [
        Insight("Customer loyalty", f"{analysis['repeat_rate_pct']:.0f}% of {analysis['customers']:,} customers have more than one record ({basis}).", "info"),
        Insight("Customer concentration", f"The top 20% of customers generate {analysis['top20_share_pct']:.0f}% of revenue.", "warning" if analysis["top20_share_pct"] > 60 else "info"),
    ]


def _profit(df, roles) -> list[Insight]:
    revenue, profit, category = roles.get("revenue"), roles.get("profit"), roles.get("category") or roles.get("product")
    if not (revenue and profit and category) or df[category].nunique() < 2:
        return []
    grouped = df.groupby(category).agg(revenue=(revenue, "sum"), profit=(profit, "sum"))
    grouped = grouped[grouped["revenue"] > 0]
    if len(grouped) < 2:
        return []
    margin = (grouped["profit"] / grouped["revenue"] * 100).sort_values()
    return [Insight("Profit margin by " + category, f"Lowest margin: '{margin.index[0]}' at {margin.iloc[0]:.1f}%. Highest: '{margin.index[-1]}' at {margin.iloc[-1]:.1f}%.", "info")]


RULES = [_data_quality, _overview, _concentration, _trend, _anomalies, _customers, _profit]


def generate_insights(df: pd.DataFrame, roles: dict) -> list[Insight]:
    insights: list[Insight] = []
    for rule in RULES:
        try:
            insights.extend(rule(df, roles))
        except Exception:  # one failing rule must never break the page
            logger.exception("Insight rule %s failed", rule.__name__)
    if not roles.get("revenue"):
        insights.append(Insight("No revenue column detected", "Sales insights need a revenue or amount column. Pick one under Column mapping.", "info"))
    return insights
