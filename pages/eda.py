"""Exploratory Data Analysis: statistics, distributions, correlations and outliers."""

import streamlit as st

from components import charts
from components.layout import page_header, require_dataset
from components.tables import show_dataframe
from utils.columns import categorical_columns, numeric_columns
from utils.stats import correlation_matrix, describe_categorical, describe_numeric, outlier_summary, top_correlations, value_counts_table

page_header("Exploratory analysis", "Understand distributions and relationships in your data.", "📈")
df = require_dataset()
numbers, texts = numeric_columns(df), categorical_columns(df)

summary_tab, distribution_tab, correlation_tab, outlier_tab = st.tabs(["Summary statistics", "Distributions", "Correlations", "Outliers"])

with summary_tab:
    st.markdown("**Number columns**")
    stats = describe_numeric(df)
    if stats.empty:
        st.info("There are no number columns.")
    else:
        show_dataframe(stats)
        st.caption("Skew near 0 means a balanced shape. A large positive skew means a long tail of high values.")
    st.markdown("**Text columns**")
    categories = describe_categorical(df)
    if categories.empty:
        st.info("There are no text columns.")
    else:
        show_dataframe(categories)

with distribution_tab:
    column = st.selectbox("Column", list(df.columns), key="eda_dist_col")
    try:
        if column in numbers:
            st.plotly_chart(charts.histogram_chart(df, column))
        else:
            table = value_counts_table(df[column], 15)
            if table.empty:
                st.info("This column has no values.")
            else:
                st.plotly_chart(charts.bar_from_table(table, "value", "count"))
                show_dataframe(table)
    except charts.ChartError as exc:
        st.warning(str(exc))

with correlation_tab:
    method = st.radio("Method", ["pearson", "spearman"], horizontal=True, key="eda_corr_method")
    st.caption("Pearson measures straight-line relationships. Spearman measures whether values rise and fall together, even if not in a straight line.")
    corr = correlation_matrix(df, method)
    if corr is None:
        st.info("Correlation needs at least two number columns that vary.")
    else:
        st.plotly_chart(charts.correlation_heatmap(corr))
        st.markdown("**Strongest relationships**")
        show_dataframe(top_correlations(corr, 8))
        st.caption("Correlation does not prove that one thing causes another.")

with outlier_tab:
    summary = outlier_summary(df)
    if summary.empty:
        st.info("There are no number columns.")
    else:
        show_dataframe(summary)
        st.caption("Outliers use the IQR rule: values far outside the middle 50% of the data. They are flagged, not removed.")
        column = st.selectbox("Look at one column", list(summary["column"]), key="eda_outlier_col")
        st.plotly_chart(charts.box_chart(df, column))
