"""Visual Analytics: build interactive charts without writing code."""

import streamlit as st

from components import charts
from components.layout import page_header, require_dataset
from utils.columns import all_date_columns, categorical_columns, numeric_columns
from utils.stats import correlation_matrix
from utils.trends import AGGREGATIONS, FREQUENCIES

page_header("Visual analytics", "Choose a chart type and the columns to plot.", "📊")
df = require_dataset()
numbers, texts, dates = numeric_columns(df), categorical_columns(df), all_date_columns(df)
NONE = "(none)"

controls, canvas = st.columns([1, 3], gap="large")

with controls:
    kind = st.selectbox("Chart type", ["Bar", "Line (over time)", "Scatter", "Histogram", "Box plot", "Pie", "Correlation heatmap"], key="va_kind")
    agg = st.selectbox("Calculation", list(AGGREGATIONS), key="va_agg") if kind in ("Bar", "Line (over time)", "Pie") else "Sum"
    figure, problem = None, None

    def optional(label, options, key):
        choice = st.selectbox(label, [NONE] + list(options), key=key)
        return None if choice == NONE else choice

    try:
        if kind == "Bar":
            if not texts:
                problem = "Bar charts need a text column to group by."
            else:
                x = st.selectbox("Group by", texts, key="va_bar_x")
                y = optional("Value (empty = count rows)", numbers, "va_bar_y")
                color = optional("Split by colour", [c for c in texts if c != x], "va_bar_color")
                top = st.slider("Show top groups", 3, 30, 15, key="va_bar_top")
                horizontal = st.checkbox("Horizontal bars", key="va_bar_h")
                figure = charts.bar_chart(df, x, y, agg, color, top, horizontal)
        elif kind == "Line (over time)":
            if not dates:
                problem = "Line charts need a date column. Convert a column to Date/time in Data Cleaning."
            else:
                x = st.selectbox("Date column", dates, key="va_line_x")
                y = optional("Value (empty = count rows)", numbers, "va_line_y")
                freq = st.selectbox("Group dates by", list(FREQUENCIES), index=2, key="va_line_freq")
                color = optional("Split into lines by", texts, "va_line_color")
                figure = charts.line_chart(df, x, y, freq, agg, color)
        elif kind == "Scatter":
            if len(numbers) < 2:
                problem = "Scatter charts need at least two number columns."
            else:
                x = st.selectbox("X axis", numbers, key="va_sc_x")
                y = st.selectbox("Y axis", numbers, index=1, key="va_sc_y")
                color = optional("Colour by", [c for c in df.columns if c not in (x, y)], "va_sc_color")
                figure = charts.scatter_chart(df, x, y, color)
        elif kind == "Histogram":
            if not numbers:
                problem = "Histograms need a number column."
            else:
                x = st.selectbox("Column", numbers, key="va_h_x")
                bins = st.slider("Number of bars", 5, 100, 30, key="va_h_bins")
                color = optional("Colour by", texts, "va_h_color")
                figure = charts.histogram_chart(df, x, bins, color)
        elif kind == "Box plot":
            if not numbers:
                problem = "Box plots need a number column."
            else:
                y = st.selectbox("Number column", numbers, key="va_b_y")
                x = optional("Compare across", texts, "va_b_x")
                figure = charts.box_chart(df, y, x)
        elif kind == "Pie":
            if not texts:
                problem = "Pie charts need a text column to split by."
            else:
                names = st.selectbox("Slices", texts, key="va_p_names")
                value = optional("Value (empty = count rows)", numbers, "va_p_value")
                top = st.slider("Show top slices", 3, 15, 8, key="va_p_top")
                figure = charts.pie_chart(df, names, value, agg, top)
        else:
            corr = correlation_matrix(df)
            if corr is None:
                problem = "A correlation heatmap needs at least two number columns that vary."
            else:
                figure = charts.correlation_heatmap(corr)
    except charts.ChartError as exc:
        problem = str(exc)

with canvas:
    if problem:
        st.warning(problem)
    elif figure is not None:
        st.plotly_chart(figure)
        st.download_button(
            "Download this chart (interactive HTML)",
            data=figure.to_html(include_plotlyjs="cdn"),
            file_name="chart.html",
            mime="text/html",
            key="va_download",
        )
        st.caption("Tip: hover for exact values, drag to zoom, and use the camera icon in the chart toolbar to save a PNG.")
