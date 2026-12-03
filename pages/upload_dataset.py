"""Upload Dataset: read a CSV/Excel file, preview it and make it the active dataset."""

import logging

import streamlit as st

from components.cards import render_kpi_row
from components.layout import flash, page_header, section_title
from components.tables import show_dataframe
from utils.config import MAX_UPLOAD_MB, PREVIEW_ROWS
from utils.file_loader import DatasetLoadError, get_sheet_names, load_dataset
from utils.state import clear_dataset, get_meta, has_dataset, load_sample_dataset, set_dataset

logger = logging.getLogger(__name__)


# Cached so the file isn't re-parsed on every click. The cache key is the file's content,
# and entries expire after 15 minutes to avoid keeping uploaded data in memory.
@st.cache_data(show_spinner="Reading your file...", max_entries=3, ttl=900)
def parse_file(file_bytes: bytes, filename: str, sheet_name: str | None):
    return load_dataset(file_bytes, filename, sheet_name)


def show_upload_preview(uploaded) -> None:
    file_bytes = uploaded.getvalue()
    try:
        sheets = get_sheet_names(file_bytes, uploaded.name)
        sheet = None
        if len(sheets) > 1:
            sheet = st.selectbox("Choose a sheet", sheets)
        elif sheets:
            sheet = sheets[0]
        df, notes = parse_file(file_bytes, uploaded.name, sheet)
    except DatasetLoadError as exc:
        st.error(str(exc))
        return
    except Exception:
        logger.exception("Unexpected error while reading %s", uploaded.name)
        st.error("Something unexpected went wrong while reading this file. Try saving it again as a new CSV or .xlsx file.")
        return

    section_title("Preview")
    render_kpi_row(
        [
            ("Rows", f"{df.shape[0]:,}", ""),
            ("Columns", f"{df.shape[1]:,}", ""),
            ("Missing cells", f"{int(df.isna().sum().sum()):,}", ""),
        ]
    )
    for note in notes:
        st.info(note)
    st.write("")
    show_dataframe(df.head(PREVIEW_ROWS))
    st.caption(f"Showing the first {min(PREVIEW_ROWS, len(df))} rows.")

    if st.button("Use this dataset", type="primary", key="use_dataset"):
        set_dataset(df, name=uploaded.name, source="upload", sheet=sheet)
        flash(f"Loaded {uploaded.name} with {len(df):,} rows and {df.shape[1]} columns.")
        st.rerun()


page_header("Upload dataset", "Add a CSV or Excel file to start analysing.", "📤")

if has_dataset():
    meta = get_meta()
    with st.container(border=True):
        info, action = st.columns([4, 1], vertical_alignment="center")
        info.markdown(
            f"**Active dataset:** {meta.get('name')}  \n"
            f"{meta.get('rows', 0):,} rows, {meta.get('columns', 0)} columns, loaded {meta.get('loaded_at', '')}"
        )
        if action.button("Remove", key="remove_dataset"):
            clear_dataset()
            flash("Dataset removed.", "info")
            st.rerun()

left, right = st.columns([3, 2], gap="large")
with left:
    uploaded = st.file_uploader(
        "Choose a file",
        type=["csv", "xlsx"],
        help=f"CSV or Excel (.xlsx) files up to {MAX_UPLOAD_MB} MB.",
    )
with right:
    with st.container(border=True):
        st.markdown("**Supported files**")
        st.markdown("- CSV (comma, semicolon, tab or pipe separated)\n- Excel `.xlsx`, including multi-sheet workbooks")
        st.caption(f"Maximum size: {MAX_UPLOAD_MB} MB. Files are processed in memory for your current session only.")
        st.markdown("**No file handy?**")
        if st.button("Load the sample sales data", key="upload_load_sample"):
            load_sample_dataset()
            flash("Loaded the built-in sample sales dataset.")
            st.rerun()

if uploaded is not None:
    show_upload_preview(uploaded)
