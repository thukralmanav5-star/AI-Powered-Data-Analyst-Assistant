"""Data Overview: automatic profile of the active dataset."""

import plotly.express as px
import streamlit as st

from components.cards import render_kpi_row
from components.layout import page_header, require_dataset, section_title
from components.tables import show_dataframe
from utils.profiler import column_profile, missing_summary, profile_dataset, quality_issues

page_header("Data overview", "A profile of every column in your dataset.", "🔎")
df = require_dataset()
profile = profile_dataset(df)

render_kpi_row(
    [
        ("Rows", f"{profile['rows']:,}", ""),
        ("Columns", f"{profile['columns']:,}", f"{profile['numeric_columns']} number, {profile['text_columns']} text, {profile['date_columns']} date"),
        ("Missing cells", f"{profile['missing_pct']:.1f}%", f"{profile['missing_cells']:,} empty values"),
        ("Duplicate rows", f"{profile['duplicate_rows']:,}", "exact copies of another row"),
        ("Memory use", f"{profile['memory_mb']:.1f} MB", ""),
    ]
)

columns_tab, missing_tab, quality_tab, preview_tab = st.tabs(["Columns", "Missing values", "Quality checks", "Data preview"])

with columns_tab:
    show_dataframe(column_profile(df))
    st.caption("Type is what the column contains. Stored as is how pandas holds it in memory.")

with missing_tab:
    missing = missing_summary(df)
    if missing.empty:
        st.success("No missing values. Every cell has a value.")
    else:
        fig = px.bar(missing, x="Column", y="Missing %", hover_data=["Missing"], title="Share of missing values by column")
        fig.update_layout(margin=dict(l=10, r=10, t=50, b=10))
        st.plotly_chart(fig)
        show_dataframe(missing)
        st.page_link("pages/data_cleaning.py", label="Fix missing values in Data Cleaning", icon=":material/cleaning_services:")

with quality_tab:
    st.caption("Automatic, rule-based checks. They point out things worth a look and do not change your data.")
    for level, message in quality_issues(df):
        {"warning": st.warning, "info": st.info, "success": st.success}[level](message)

with preview_tab:
    if len(df) <= 5:
        show_dataframe(df)
    else:
        left, right = st.columns([2, 1])
        mode = left.radio("Show", ["First rows", "Last rows", "Random sample"], horizontal=True)
        count = right.slider("Rows", 5, min(200, len(df)), min(25, len(df))) if len(df) > 6 else len(df)
        shown = df.head(count) if mode == "First rows" else df.tail(count) if mode == "Last rows" else df.sample(count, random_state=1)
        show_dataframe(shown)
