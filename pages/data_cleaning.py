"""Data Cleaning: fix common problems, with a change log, undo and reset."""

import pandas as pd
import streamlit as st

from components.cards import render_kpi_row
from components.layout import flash, page_header, require_dataset, section_title
from components.tables import show_dataframe
from utils import cleaner
from utils.cleaner import CleaningError
from utils.columns import categorical_columns, is_numeric, numeric_columns
from utils.profiler import missing_summary
from utils.state import can_undo, get_cleaning_log, get_original, reset_to_original, undo_last_change, update_active_dataset
from utils.stats import iqr_bounds, outlier_mask

page_header("Data cleaning", "Fix common problems. Every change is logged and can be undone.", "🧹")
df = require_dataset()
original = get_original()


def apply(operation, *args, **kwargs) -> None:
    """Run a cleaning function, save the result and refresh the page."""
    try:
        new_df, message = operation(df, *args, **kwargs)
    except CleaningError as exc:
        st.error(str(exc))
        return
    update_active_dataset(new_df, message)
    flash(message)
    st.rerun()


# ---------- Before / after ----------
now_missing, was_missing = int(df.isna().sum().sum()), int(original.isna().sum().sum())
render_kpi_row(
    [
        ("Rows", f"{len(df):,}", f"{len(df) - len(original):+,} vs original"),
        ("Columns", f"{df.shape[1]:,}", f"{df.shape[1] - original.shape[1]:+,} vs original"),
        ("Missing cells", f"{now_missing:,}", f"{now_missing - was_missing:+,} vs original"),
        ("Duplicate rows", f"{int(df.duplicated().sum()):,}", f"{int(original.duplicated().sum()):,} originally"),
    ]
)
st.write("")

missing_tab, duplicates_tab, types_tab, outliers_tab, columns_tab = st.tabs(
    ["Missing values", "Duplicates", "Types and text", "Outliers", "Remove columns"]
)

with missing_tab:
    summary = missing_summary(df)
    if summary.empty:
        st.success("There are no missing values.")
    else:
        show_dataframe(summary)
        st.markdown("**Remove rows with missing values**")
        chosen = st.multiselect("Columns to check", list(summary["Column"]), default=list(summary["Column"]), key="drop_missing_cols")
        if st.button("Remove these rows", key="drop_missing_btn"):
            apply(cleaner.drop_missing_rows, chosen)

        st.markdown("**Fill missing values in one column**")
        column = st.selectbox("Column", list(summary["Column"]), key="fill_col")
        methods = {"Most common value": "mode", "Fixed value": "constant"}
        if is_numeric(df[column]):
            methods = {"Average (mean)": "mean", "Median": "median", **methods}
        method_label = st.selectbox("Fill with", list(methods), key="fill_method")
        fixed = st.text_input("Value to use", key="fill_value") if methods[method_label] == "constant" else None
        if st.button("Fill missing values", key="fill_btn"):
            apply(cleaner.fill_missing, column, methods[method_label], fixed)

with duplicates_tab:
    count = int(df.duplicated().sum())
    st.metric("Duplicate rows (compared on all columns)", f"{count:,}")
    subset = st.multiselect("Compare only these columns (leave empty to compare every column)", list(df.columns), key="dup_subset")
    keep = st.radio("Keep", ["first", "last"], horizontal=True, key="dup_keep")
    if count:
        with st.expander("See duplicate rows"):
            show_dataframe(df[df.duplicated(keep=False)].head(50))
    if st.button("Remove duplicates", key="dup_btn"):
        apply(cleaner.drop_duplicates, subset, keep)

with types_tab:
    st.markdown("**Change a column's type**")
    left, right = st.columns(2)
    column = left.selectbox("Column", list(df.columns), key="type_col")
    target = right.selectbox("Convert to", ["Number", "Text", "Date/time"], key="type_target")
    st.caption(f"Currently stored as: {df[column].dtype}. Values that can't be converted become missing, and you'll be told how many.")
    if st.button("Convert column", key="type_btn"):
        apply(cleaner.convert_type, column, {"Number": "number", "Text": "text", "Date/time": "datetime"}[target])

    st.markdown("**Tidy text**")
    text_cols = categorical_columns(df)
    if not text_cols:
        st.info("There are no text columns.")
    else:
        chosen = st.multiselect("Remove extra spaces at the start and end of", text_cols, key="trim_cols")
        if st.button("Trim spaces", key="trim_btn"):
            apply(cleaner.trim_text, chosen)
        left, right = st.columns(2)
        case_col = left.selectbox("Change letter case of", text_cols, key="case_col")
        case = right.selectbox("To", ["lower", "UPPER", "Title"], key="case_kind")
        if st.button("Change case", key="case_btn"):
            apply(cleaner.change_text_case, case_col, case.lower())

with outliers_tab:
    numbers = numeric_columns(df)
    if not numbers:
        st.info("There are no number columns.")
    else:
        column = st.selectbox("Number column", numbers, key="outlier_col")
        lower, upper = iqr_bounds(df[column])
        found = int(outlier_mask(df[column]).sum())
        st.write(f"Typical range (IQR rule): **{lower:,.4g}** to **{upper:,.4g}**. Values outside it: **{found:,}**.")
        st.caption("Outliers are not always errors. A very large order may be real, so check before removing.")
        left, right = st.columns(2)
        if left.button("Remove outlier rows", key="outlier_remove"):
            apply(cleaner.handle_outliers, column, "remove")
        if right.button("Cap values to the range", key="outlier_cap"):
            apply(cleaner.handle_outliers, column, "cap")

with columns_tab:
    drop = st.multiselect("Columns to remove", list(df.columns), key="drop_cols")
    if st.button("Remove columns", key="drop_cols_btn"):
        apply(cleaner.drop_columns, drop)

# ---------- Change log ----------
section_title("Change log")
log = get_cleaning_log()
if log:
    show_dataframe(pd.DataFrame(log))
else:
    st.caption("No changes yet. The dataset is exactly as you uploaded it.")

left, right, _ = st.columns([1, 1, 3])
if left.button("Undo last change", key="undo_btn", disabled=not can_undo()):
    undo_last_change()
    flash("Last change undone.", "info")
    st.rerun()
if right.button("Reset to original", key="reset_btn", disabled=not log):
    reset_to_original()
    flash("The dataset was reset to the original upload.", "info")
    st.rerun()
