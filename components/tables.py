"""Table display helpers."""

from __future__ import annotations

import pandas as pd
import streamlit as st


def show_dataframe(df: pd.DataFrame, height: int | None = None) -> None:
    """Display a DataFrame. Falls back to text if a column has a type the browser table can't draw."""
    options = {"height": height} if height else {}
    try:
        st.dataframe(df, **options)
    except Exception:
        st.dataframe(df.astype(str), **options)
