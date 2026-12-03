"""Business Insights: sales, customer, trend and anomaly analysis with rule-based findings."""

import streamlit as st

from components import charts
from components.cards import render_insights, render_kpi_row
from components.layout import page_header, require_dataset, section_title
from components.tables import show_dataframe
from utils.business_metrics import ROLE_LABELS, ROLES, customer_analysis, detect_roles, sales_summary, top_n
from utils.columns import numeric_columns, parse_dates
from utils.insights import choose_frequency, fmt, generate_insights
from utils.state import KEY_ROLES
from utils.trends import FREQUENCIES, aggregate_time_series, detect_anomalies, linear_trend

page_header("Business insights", "Plain-English findings from your sales and customer data.", "💡")
df = require_dataset()
NONE = "(none)"

# ---------- Column mapping: auto-detected, editable ----------
if st.session_state.get(KEY_ROLES) is None:
    st.session_state[KEY_ROLES] = detect_roles(df)
roles = dict(st.session_state[KEY_ROLES])

with st.expander("Column mapping (detected from column names, change if wrong)"):
    columns = list(df.columns)
    grid = st.columns(3)
    for index, role in enumerate(ROLES):
        current = roles.get(role)
        options = [NONE] + columns
        choice = grid[index % 3].selectbox(ROLE_LABELS[role], options, index=options.index(current) if current in options else 0, key=f"role_{role}")
        roles[role] = None if choice == NONE else choice
    st.session_state[KEY_ROLES] = roles
    st.caption("Roles are matched by name, so results are only as good as this mapping.")

if not any(roles.get(r) for r in ("revenue", "date", "customer", "product", "category", "region")):
    st.info("No sales-style columns were detected. Use Column mapping above to choose them, or try the sample sales dataset.")
    st.stop()

summary = sales_summary(df, roles)
cards = [("Orders" if roles.get("order_id") else "Rows", f"{summary['orders']:,}", "")]
if "revenue_total" in summary:
    cards += [("Total revenue", fmt(summary["revenue_total"]), roles["revenue"]), ("Average order value", fmt(summary["avg_order_value"]), "revenue per order")]
if "profit_margin_pct" in summary:
    cards.append(("Profit margin", f"{summary['profit_margin_pct']:.1f}%", ""))
render_kpi_row(cards)
st.write("")

insights_tab, sales_tab, customers_tab, trends_tab = st.tabs(["Insights", "Sales breakdown", "Customers", "Trends and anomalies"])

with insights_tab:
    st.caption("Every insight comes from a transparent rule applied to your data. No AI model is involved.")
    found = generate_insights(df, roles)
    if found:
        render_insights(found)
    else:
        st.info("Not enough recognised columns to generate insights.")

with sales_tab:
    breakdowns = [(r, roles[r]) for r in ("category", "product", "region") if roles.get(r)]
    if not breakdowns:
        st.info("Choose a category, product or region column in Column mapping to see breakdowns.")
    for role, column in breakdowns:
        section_title(f"By {role}: {column}")
        table = top_n(df, column, roles.get("revenue"), n=10)
        try:
            st.plotly_chart(charts.bar_from_table(table, column, "value"), key=f"bi_bar_{role}")
        except Exception:
            pass
        show_dataframe(table.rename(columns={"value": "revenue" if roles.get("revenue") else "rows"}))

with customers_tab:
    analysis = customer_analysis(df, roles)
    if analysis is None:
        st.info("Choose a customer column in Column mapping to analyse customers.")
    else:
        render_kpi_row(
            [
                ("Customers", f"{analysis['customers']:,}", ""),
                ("Repeat customers", f"{analysis['repeat_rate_pct']:.0f}%", "more than one order" if analysis["uses_order_id"] else "more than one row"),
                ("Top 20% share", f"{analysis['top20_share_pct']:.0f}%", "of revenue" if analysis["uses_revenue"] else "of rows"),
                ("Avg per customer", fmt(analysis["avg_revenue_per_customer"]), ""),
            ]
        )
        section_title("Customer value tiers")
        show_dataframe(analysis["tiers"])
        section_title("Top customers")
        show_dataframe(analysis["table"].head(15).drop(columns=["tier"]).rename(columns={"customer": roles["customer"]}))

with trends_tab:
    date_col = roles.get("date")
    if not date_col:
        st.info("Choose a date column in Column mapping to see trends over time.")
    else:
        metrics = numeric_columns(df)
        default = metrics.index(roles["revenue"]) if roles.get("revenue") in metrics else 0
        left, middle, right = st.columns(3)
        metric = left.selectbox("Measure", metrics, index=default, key="bi_metric") if metrics else None
        parsed = parse_dates(df[date_col])
        valid_dates = parsed.dropna()
        if valid_dates.empty or metric is None:
            st.warning(f"'{date_col}' has no readable dates, or there is no number column to measure.")
        else:
            freqs = list(FREQUENCIES)
            freq = middle.selectbox("Group by", freqs, index=freqs.index(choose_frequency(valid_dates)), key="bi_freq")
            agg = right.selectbox("Calculation", ["Sum", "Average"], key="bi_agg")
            ts = aggregate_time_series(df, date_col, metric, freq, agg)
            flagged = detect_anomalies(ts)
            st.plotly_chart(charts.trend_figure(flagged, f"{agg} of {metric} by {freq.lower()}", f"{agg} of {metric}"), key="bi_trend")
            trend = linear_trend(ts)
            if trend:
                st.write(f"Fitted trend: **{trend['direction']}** ({trend['relative_change'] * 100:+.0f}% over the period, R² {trend['r2']:.2f}).")
            unusual = flagged[flagged["is_anomaly"]][["period", "value", "expected", "score"]]
            if unusual.empty:
                st.success("No unusual periods were detected." if len(ts) >= 8 else "At least 8 periods are needed to look for unusual ones.")
            else:
                st.warning(f"{len(unusual)} unusual period(s) detected.")
                show_dataframe(unusual.round(2))
            st.caption("Method: the straight-line trend is removed, then periods far from what is typical (robust z-score above 3.5) are flagged. Seasonal peaks may be flagged too.")
