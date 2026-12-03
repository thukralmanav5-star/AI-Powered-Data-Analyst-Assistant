"""Home Dashboard: welcome screen, dataset summary and platform status."""

import pandas as pd
import streamlit as st

from components.cards import render_feature_cards, render_kpi_row
from components.layout import hero, page_header, section_title
from components.tables import show_dataframe
from utils.state import get_dataset, get_meta, has_dataset, load_sample_dataset

page_header("Home dashboard")

if has_dataset():
    df = get_dataset()
    meta = get_meta()

    hero(
        "Your dataset is ready",
        f"{meta.get('name', 'Dataset')} is loaded. Pick a page from the sidebar to keep working with it.",
    )

    missing = int(df.isna().sum().sum())
    missing_pct = missing / max(df.size, 1) * 100
    memory_mb = df.memory_usage(deep=True).sum() / 1024**2
    render_kpi_row(
        [
            ("Rows", f"{df.shape[0]:,}", "records in the dataset"),
            ("Columns", f"{df.shape[1]:,}", "fields per record"),
            ("Missing cells", f"{missing_pct:.1f}%", f"{missing:,} empty values"),
            ("Memory use", f"{memory_mb:.1f} MB", f"loaded {meta.get('loaded_at', '')}"),
        ]
    )

    section_title("Preview")
    show_dataframe(df.head(10))
    st.caption("First 10 rows. See Data Overview for the full profile.")

    section_title("Next steps")
    first, second, third, fourth = st.columns(4)
    first.page_link("pages/data_overview.py", label="Data overview", icon=":material/table_view:")
    second.page_link("pages/data_cleaning.py", label="Clean the data", icon=":material/cleaning_services:")
    third.page_link("pages/visual_analytics.py", label="Build charts", icon=":material/bar_chart:")
    fourth.page_link("pages/ai_assistant.py", label="Ask a question", icon=":material/chat:")
else:
    hero(
        "Turn a spreadsheet into answers",
        "Upload a CSV or Excel file and explore it in one place: profile, clean, chart, query and report.",
    )
    left, right, _ = st.columns([1, 1.3, 2])
    left.page_link("pages/upload_dataset.py", label="Upload a dataset", icon=":material/upload_file:")
    if right.button("Try the sample sales data", key="home_load_sample"):
        load_sample_dataset()
        st.rerun()

    section_title("How it works")
    render_feature_cards(
        [
            ("📤", "Upload", "Add a CSV or Excel (.xlsx) file up to 50 MB and preview it instantly.", "live"),
            ("🔎", "Explore", "Profile columns, fix missing values, chart, query and get insights.", "live"),
            ("📄", "Report", "Download your findings as Excel, CSV or HTML.", "live"),
        ]
    )

section_title("What you can do here")
st.dataframe(
    pd.DataFrame(
        [
            ("Upload Dataset", "Read CSV and Excel files, preview and validate them"),
            ("Data Overview", "Column profile, missing values and data-quality checks"),
            ("Data Cleaning", "Fix missing values, duplicates, types and outliers, with undo"),
            ("Exploratory Analysis", "Statistics, distributions, correlations and outliers"),
            ("Visual Analytics", "Interactive bar, line, scatter, histogram, box and pie charts"),
            ("SQL Query Lab", "Read-only SQL on your data, with a safety guard"),
            ("AI Data Assistant", "Rule-based Q&A on a fixed set of question types (not a language model)"),
            ("Business Insights", "Sales, customer, trend and anomaly findings from transparent rules"),
            ("Export Reports", "CSV, Excel and HTML reports"),
        ],
        columns=["Page", "What it does"],
    ),
    hide_index=True,
)
