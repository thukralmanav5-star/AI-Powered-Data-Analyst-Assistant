"""Export Reports: download CSV, Excel and HTML reports."""

import streamlit as st

from components.layout import page_header, require_dataset, section_title
from utils.business_metrics import detect_roles
from utils.exporter import build_excel_report, build_html_report, dataset_to_csv_bytes
from utils.insights import generate_insights
from utils.state import KEY_ROLES, get_cleaning_log, get_meta, get_version

page_header("Export reports", "Download your data and findings.", "📄")
df = require_dataset()
name = get_meta().get("name", "dataset")
version = get_version()
stem = name.rsplit(".", 1)[0].replace(" ", "_")
log = get_cleaning_log()

st.caption("Exports use the current dataset, including any cleaning you have done. Text that could run as a spreadsheet formula is neutralised for safety.")


def prepared(key: str):
    """A previously built file, but only if it still matches the current data."""
    item = st.session_state.get(key)
    return item["data"] if item and item["version"] == version else None


def store(key: str, data) -> None:
    st.session_state[key] = {"version": version, "data": data}


def insights_for_report():
    roles = st.session_state.get(KEY_ROLES) or detect_roles(df)
    return generate_insights(df, roles)


section_title("CSV")
st.download_button("Download cleaned data (CSV)", dataset_to_csv_bytes(df), f"{stem}_clean.csv", "text/csv", key="dl_csv")

section_title("Excel workbook")
st.caption("Sheets: summary, column profile, statistics, missing values, cleaning log, insights and the data itself.")
include_data = st.checkbox("Include the full data sheet", value=len(df) <= 100_000, key="xl_data")
include_insights = st.checkbox("Include business insights", value=True, key="xl_insights")
if len(df) > 100_000 and include_data:
    st.warning("Large datasets make the Excel file big and slow to build. Consider the CSV download instead.")
if st.button("Build Excel report", key="xl_build"):
    with st.spinner("Building the workbook..."):
        store("export_xlsx", build_excel_report(df, name, log, insights_for_report() if include_insights else None, include_data))
data = prepared("export_xlsx")
if data:
    st.download_button("Download Excel report", data, f"{stem}_report.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", key="dl_xlsx")

section_title("HTML report")
st.caption("One self-contained file that opens in any browser and prints cleanly. Includes quality checks, statistics and charts.")
include_charts = st.checkbox("Include charts", value=True, key="html_charts")
if st.button("Build HTML report", key="html_build"):
    with st.spinner("Building the report..."):
        store("export_html", build_html_report(df, name, log, insights_for_report(), include_charts).encode("utf-8"))
data = prepared("export_html")
if data:
    st.download_button("Download HTML report", data, f"{stem}_report.html", "text/html", key="dl_html")
