"""SQL Query Lab: run safe, read-only SQL against the active dataset."""

import streamlit as st

from components.layout import page_header, require_dataset, section_title
from components.tables import show_dataframe
from database.sql_guard import UnsafeQueryError
from database.sqlite_manager import MAX_ROWS, QUERY_TIMEOUT_SECONDS, TABLE_NAME, QueryExecutionError, sql_safe_columns
from utils.columns import categorical_columns, numeric_columns
from utils.state import get_sql_manager

page_header("SQL query lab", "Query your dataset with SQL. Read-only and safe.", "🗄️")
df = require_dataset()
manager = get_sql_manager(df)
safe_df, mapping = sql_safe_columns(df)

if "sql_history" not in st.session_state:
    st.session_state["sql_history"] = []
if "sql_text" not in st.session_state:
    st.session_state["sql_text"] = f"SELECT * FROM {TABLE_NAME} LIMIT 20"

numbers, texts = numeric_columns(safe_df), categorical_columns(safe_df)
examples = {
    "Preview 20 rows": f"SELECT * FROM {TABLE_NAME} LIMIT 20",
    "Count rows": f"SELECT COUNT(*) AS total_rows FROM {TABLE_NAME}",
}
if texts and numbers:
    examples[f"Top 10 {texts[0]} by total {numbers[0]}"] = (
        f"SELECT {texts[0]}, COUNT(*) AS rows_count, ROUND(SUM({numbers[0]}), 2) AS total_{numbers[0]}\n"
        f"FROM {TABLE_NAME}\nGROUP BY {texts[0]}\nORDER BY total_{numbers[0]} DESC\nLIMIT 10"
    )
if numbers:
    examples[f"Summary of {numbers[0]}"] = (
        f"SELECT MIN({numbers[0]}) AS min_value, ROUND(AVG({numbers[0]}), 2) AS average, MAX({numbers[0]}) AS max_value\nFROM {TABLE_NAME}"
    )


if st.session_state.get("sql_example") not in examples:
    st.session_state.pop("sql_example", None)  # a new dataset has different example queries


def insert_example() -> None:
    st.session_state["sql_text"] = examples[st.session_state["sql_example"]]


editor, side = st.columns([3, 2], gap="large")

with side:
    with st.container(border=True):
        st.markdown(f"**Table:** `{TABLE_NAME}`")
        schema = manager.get_schema()
        show_dataframe(schema[["sql_column", "sql_type"]], height=260)
        renamed = {o: n for o, n in mapping.items() if o != n}
        if renamed:
            st.caption("Some column names were simplified for SQL: " + ", ".join(f"{o} → {n}" for o, n in list(renamed.items())[:6]))
    st.selectbox("Example queries", list(examples), key="sql_example", on_change=insert_example)
    st.caption(f"Only a single SELECT is run. Results are limited to {MAX_ROWS:,} rows and {QUERY_TIMEOUT_SECONDS} seconds. Your data is never modified.")

with editor:
    sql = st.text_area("SQL query", key="sql_text", height=200)
    run = st.button("Run query", type="primary", key="sql_run")

if run:
    try:
        result = manager.run_query(sql)
    except UnsafeQueryError as exc:
        st.error(f"Blocked: {exc}")
    except QueryExecutionError as exc:
        st.error(f"The query could not run: {exc}")
    else:
        history = st.session_state["sql_history"]
        if sql not in history:
            history.insert(0, sql)
        del history[10:]
        section_title("Result")
        st.caption(f"{len(result.data):,} rows in {result.seconds * 1000:.0f} ms")
        if result.truncated:
            st.warning(f"Only the first {MAX_ROWS:,} rows are shown. Add a LIMIT or a WHERE clause to narrow the result.")
        show_dataframe(result.data)
        st.download_button("Download result as CSV", result.data.to_csv(index=False).encode("utf-8-sig"), "query_result.csv", "text/csv", key="sql_download")

if st.session_state["sql_history"]:
    with st.expander("Recent queries"):
        for item in st.session_state["sql_history"]:
            st.code(item, language="sql")
