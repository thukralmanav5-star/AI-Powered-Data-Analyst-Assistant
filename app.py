"""Entry point. Run with:  streamlit run app.py

This file only does three things: configure the page, build the sidebar
navigation, and run the page the user selected. No analysis code lives here.
"""

import streamlit as st

st.set_page_config(
    page_title="Analyst Assistant",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

from components.layout import load_css, render_logo, render_sidebar_status  # noqa: E402
from utils.state import init_state  # noqa: E402

init_state()
load_css()
render_logo()

navigation = st.navigation(
    {
        "Workspace": [
            st.Page("pages/home.py", title="Home Dashboard", icon=":material/dashboard:", default=True),
            st.Page("pages/upload_dataset.py", title="Upload Dataset", icon=":material/upload_file:"),
        ],
        "Prepare": [
            st.Page("pages/data_overview.py", title="Data Overview", icon=":material/table_view:"),
            st.Page("pages/data_cleaning.py", title="Data Cleaning", icon=":material/cleaning_services:"),
        ],
        "Analyze": [
            st.Page("pages/eda.py", title="Exploratory Analysis", icon=":material/query_stats:"),
            st.Page("pages/visual_analytics.py", title="Visual Analytics", icon=":material/bar_chart:"),
            st.Page("pages/sql_lab.py", title="SQL Query Lab", icon=":material/database:"),
        ],
        "Insights": [
            st.Page("pages/ai_assistant.py", title="AI Data Assistant", icon=":material/chat:"),
            st.Page("pages/business_insights.py", title="Business Insights", icon=":material/lightbulb:"),
        ],
        "Output": [
            st.Page("pages/export_reports.py", title="Export Reports", icon=":material/download:"),
            st.Page("pages/settings.py", title="Settings", icon=":material/settings:"),
        ],
    }
)

render_sidebar_status()
navigation.run()
