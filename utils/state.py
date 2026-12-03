"""Helpers for the app's session state.

Streamlit re-runs the whole script after every click. `st.session_state` is the
memory that survives those re-runs, so the dataset, its change history and the
chat history live there. This is the only file in utils/ that imports Streamlit.
"""

from __future__ import annotations

from datetime import datetime

import pandas as pd
import streamlit as st

from database.sqlite_manager import SQLiteManager
from utils.sample_data import build_sales_sample

KEY_ORIGINAL = "df_original"  # untouched copy, so cleaning can always be reset
KEY_ACTIVE = "df_active"  # the copy every page works with
KEY_META = "dataset_meta"  # name, source, size, load time
KEY_VERSION = "dataset_version"  # increases whenever the active data changes
KEY_LOG = "cleaning_log"  # list of {step, action, rows, columns, time}
KEY_HISTORY = "df_history"  # previous versions, for Undo
KEY_SQL = "sql_manager"
KEY_SQL_VERSION = "sql_manager_version"
KEY_CHAT = "chat_history"
KEY_ROLES = "business_roles"
MAX_UNDO_STEPS = 5


def init_state() -> None:
    """Create empty entries on the first run of a session."""
    defaults = {
        KEY_ORIGINAL: None, KEY_ACTIVE: None, KEY_META: {}, KEY_VERSION: 0, KEY_LOG: [],
        KEY_HISTORY: [], KEY_SQL: None, KEY_SQL_VERSION: -1, KEY_CHAT: [], KEY_ROLES: None,
    }
    for key, value in defaults.items():
        st.session_state.setdefault(key, value)


def has_dataset() -> bool:
    return st.session_state.get(KEY_ACTIVE) is not None


def get_dataset() -> pd.DataFrame | None:
    return st.session_state.get(KEY_ACTIVE)


def get_original() -> pd.DataFrame | None:
    return st.session_state.get(KEY_ORIGINAL)


def get_meta() -> dict:
    return st.session_state.get(KEY_META) or {}


def get_version() -> int:
    return st.session_state.get(KEY_VERSION, 0)


def get_cleaning_log() -> list[dict]:
    return st.session_state.get(KEY_LOG, [])


def can_undo() -> bool:
    return bool(st.session_state.get(KEY_HISTORY))


def _close_sql() -> None:
    manager = st.session_state.get(KEY_SQL)
    if manager is not None:
        manager.close()
    st.session_state[KEY_SQL] = None
    st.session_state[KEY_SQL_VERSION] = -1


def _touch(df: pd.DataFrame) -> None:
    """Record that the active data changed (updates size info and invalidates cached views)."""
    st.session_state[KEY_META] = {**get_meta(), "rows": int(df.shape[0]), "columns": int(df.shape[1])}
    st.session_state[KEY_VERSION] = get_version() + 1
    _close_sql()


def set_dataset(df: pd.DataFrame, name: str, source: str, sheet: str | None = None) -> None:
    """Store a dataset as the active dataset and clear everything tied to the previous one."""
    st.session_state[KEY_ORIGINAL] = df.copy()
    st.session_state[KEY_ACTIVE] = df.copy()
    st.session_state[KEY_META] = {
        "name": name,
        "source": source,
        "sheet": sheet,
        "rows": int(df.shape[0]),
        "columns": int(df.shape[1]),
        "loaded_at": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    st.session_state[KEY_LOG] = []
    st.session_state[KEY_HISTORY] = []
    st.session_state[KEY_CHAT] = []
    st.session_state[KEY_ROLES] = None
    st.session_state[KEY_VERSION] = get_version() + 1
    _close_sql()


def load_sample_dataset() -> None:
    set_dataset(build_sales_sample(), name="sales_sample (demo data)", source="sample")


def update_active_dataset(new_df: pd.DataFrame, action: str) -> None:
    """Replace the active dataset after a cleaning step. Keeps the old version for Undo."""
    current = st.session_state[KEY_ACTIVE]
    history = st.session_state[KEY_HISTORY] + [current]
    st.session_state[KEY_HISTORY] = history[-MAX_UNDO_STEPS:]
    st.session_state[KEY_ACTIVE] = new_df.reset_index(drop=True)
    st.session_state[KEY_LOG] = get_cleaning_log() + [
        {
            "step": len(get_cleaning_log()) + 1,
            "action": action,
            "rows after": int(new_df.shape[0]),
            "columns after": int(new_df.shape[1]),
            "time": datetime.now().strftime("%H:%M:%S"),
        }
    ]
    st.session_state[KEY_ROLES] = None
    _touch(new_df)


def undo_last_change() -> bool:
    history = st.session_state.get(KEY_HISTORY, [])
    if not history:
        return False
    previous = history.pop()
    st.session_state[KEY_ACTIVE] = previous
    st.session_state[KEY_LOG] = get_cleaning_log()[:-1]
    st.session_state[KEY_ROLES] = None
    _touch(previous)
    return True


def reset_to_original() -> None:
    original = st.session_state[KEY_ORIGINAL]
    st.session_state[KEY_ACTIVE] = original.copy()
    st.session_state[KEY_HISTORY] = []
    st.session_state[KEY_LOG] = []
    st.session_state[KEY_ROLES] = None
    _touch(original)


def clear_dataset() -> None:
    for key in (KEY_ORIGINAL, KEY_ACTIVE, KEY_ROLES):
        st.session_state[key] = None
    st.session_state[KEY_META] = {}
    st.session_state[KEY_LOG] = []
    st.session_state[KEY_HISTORY] = []
    st.session_state[KEY_CHAT] = []
    st.session_state[KEY_VERSION] = get_version() + 1
    _close_sql()


def get_sql_manager(df: pd.DataFrame) -> SQLiteManager:
    """The SQLite copy of the active dataset, rebuilt automatically when the data changes."""
    manager = st.session_state.get(KEY_SQL)
    if manager is None or st.session_state.get(KEY_SQL_VERSION) != get_version():
        if manager is not None:
            manager.close()
        manager = SQLiteManager()
        manager.load_dataframe(df)
        st.session_state[KEY_SQL] = manager
        st.session_state[KEY_SQL_VERSION] = get_version()
    return manager
