"""Settings: environment info, limits, AI provider status and session reset."""

import platform

import numpy as np
import pandas as pd
import streamlit as st

from ai.registry import get_provider
from components.layout import flash, page_header, section_title
from utils.config import AI_PROVIDER, APP_FULL_NAME, APP_VERSION, MAX_ROWS, MAX_UPLOAD_MB
from utils.state import clear_dataset, has_dataset

page_header("Settings", "Appearance, limits and AI provider status.", "⚙️")

section_title("Appearance")
st.markdown(
    "Switch between light and dark mode from the Streamlit menu in the top-right corner "
    "(three dots, then **Settings**, then **Theme**). The whole interface adapts automatically."
)

section_title("AI provider")
provider, notice = get_provider(AI_PROVIDER)
st.info(f"Active engine: **{provider.label}**. " + ("It is built on a language model." if provider.is_llm else "It answers a fixed set of question types with real calculations on your data and is not a language model."))
if notice:
    st.warning(notice)
st.caption("API keys are read from environment variables or Streamlit secrets, never from the repository, and are never displayed.")

section_title("Limits")
st.dataframe(
    pd.DataFrame(
        [("Maximum upload size", f"{MAX_UPLOAD_MB} MB"), ("Maximum rows", f"{MAX_ROWS:,}"), ("Supported formats", "CSV, XLSX")],
        columns=["Setting", "Value"],
    ),
    hide_index=True,
)

section_title("Session")
if st.button("Clear dataset and reset session", key="reset_session", disabled=not has_dataset()):
    clear_dataset()
    flash("Session reset. The dataset has been removed.", "info")
    st.rerun()

section_title("About")
st.dataframe(
    pd.DataFrame(
        [
            ("Application", APP_FULL_NAME),
            ("Version", APP_VERSION),
            ("Python", platform.python_version()),
            ("Streamlit", st.__version__),
            ("pandas", pd.__version__),
            ("NumPy", np.__version__),
        ],
        columns=["Item", "Value"],
    ),
    hide_index=True,
)
