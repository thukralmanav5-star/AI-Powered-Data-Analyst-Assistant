"""Layout helpers shared by every page: headers, empty states, sidebar, CSS."""

from __future__ import annotations

import html
from pathlib import Path

import pandas as pd
import streamlit as st

from utils.config import APP_NAME, APP_VERSION
from utils.state import get_dataset, get_meta, has_dataset

ROOT = Path(__file__).resolve().parent.parent
CSS_PATH = ROOT / "assets" / "style.css"
LOGO_PATH = ROOT / "assets" / "logo.svg"
FLASH_KEY = "_flash"


def load_css() -> None:
    """Inject the custom stylesheet. If the file is missing the app still works."""
    try:
        css = CSS_PATH.read_text(encoding="utf-8")
    except OSError:
        return
    st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)


def render_logo() -> None:
    if LOGO_PATH.exists():
        st.logo(str(LOGO_PATH), size="large")


# ---------- One-time messages that survive a st.rerun() ----------
def flash(message: str, kind: str = "success") -> None:
    st.session_state[FLASH_KEY] = (kind, message)


def show_flash() -> None:
    item = st.session_state.pop(FLASH_KEY, None)
    if not item:
        return
    kind, message = item
    {"success": st.success, "warning": st.warning, "error": st.error}.get(kind, st.info)(message)


# ---------- Page building blocks ----------
def page_header(title: str, subtitle: str = "", icon: str = "") -> None:
    show_flash()
    icon_html = f"{html.escape(icon)} " if icon else ""
    sub_html = f'<div class="page-sub">{html.escape(subtitle)}</div>' if subtitle else ""
    st.markdown(
        f'<div class="page-header"><div class="page-title">{icon_html}{html.escape(title)}</div>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def section_title(text: str) -> None:
    st.markdown(f'<div class="section-title">{html.escape(text)}</div>', unsafe_allow_html=True)


def hero(title: str, text: str) -> None:
    st.markdown(
        f'<div class="hero"><div class="hero-title">{html.escape(title)}</div>'
        f'<div class="hero-text">{html.escape(text)}</div></div>',
        unsafe_allow_html=True,
    )


def empty_state(title: str, message: str) -> None:
    st.markdown(
        f'<div class="empty-state"><div class="empty-title">{html.escape(title)}</div>'
        f'<div class="empty-text">{html.escape(message)}</div></div>',
        unsafe_allow_html=True,
    )


def require_dataset() -> pd.DataFrame:
    """Return the active dataset, or show a friendly prompt and stop the page."""
    df = get_dataset()
    if df is None:
        empty_state("No dataset loaded yet", "Upload a CSV or Excel file to use this page.")
        st.page_link("pages/upload_dataset.py", label="Upload a dataset", icon=":material/upload_file:")
        st.stop()
    return df


def render_sidebar_status() -> None:
    """Show which dataset is active, below the navigation menu."""
    with st.sidebar:
        st.divider()
        if has_dataset():
            meta = get_meta()
            name = html.escape(str(meta.get("name", "dataset")))
            size = f"{meta.get('rows', 0):,} rows, {meta.get('columns', 0)} columns"
            body = (
                '<div class="side-card"><div class="side-label">Active dataset</div>'
                f'<div class="side-name">{name}</div><div class="side-meta">{size}</div></div>'
            )
        else:
            body = (
                '<div class="side-card"><div class="side-label">Active dataset</div>'
                '<div class="side-name">None loaded</div>'
                '<div class="side-meta">Open Upload Dataset to begin.</div></div>'
            )
        st.markdown(body, unsafe_allow_html=True)
        st.caption(f"{APP_NAME} v{APP_VERSION}")
