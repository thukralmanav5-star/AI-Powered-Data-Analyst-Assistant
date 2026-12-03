"""Runs validated, read-only SQL queries against the active dataset using SQLite.

The dataset is copied into an in-memory SQLite table called "data". Your original
file and DataFrame are never changed by anything done here.
"""

from __future__ import annotations

import re
import sqlite3
import time
from dataclasses import dataclass

import pandas as pd

from database.sql_guard import UnsafeQueryError, validate_query

TABLE_NAME = "data"
MAX_ROWS = 10_000
QUERY_TIMEOUT_SECONDS = 10

_ALLOWED_ACTIONS = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    getattr(sqlite3, "SQLITE_RECURSIVE", 33),
}


class QueryExecutionError(Exception):
    """The query was allowed but SQLite could not run it."""


@dataclass
class QueryResult:
    data: pd.DataFrame
    truncated: bool
    seconds: float


def sql_safe_columns(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Rename columns to simple SQL-friendly names. Returns the new frame and {original: new}."""
    mapping: dict[str, str] = {}
    used: set[str] = set()
    for position, original in enumerate(df.columns, start=1):
        name = re.sub(r"\W+", "_", str(original)).strip("_") or f"column_{position}"
        if name[0].isdigit():
            name = f"c_{name}"
        base, counter = name, 2
        while name.lower() in used:
            name, counter = f"{base}_{counter}", counter + 1
        used.add(name.lower())
        mapping[str(original)] = name
    return df.rename(columns=mapping), mapping


def _authorizer(action, arg1, arg2, db_name, source):
    return sqlite3.SQLITE_OK if action in _ALLOWED_ACTIONS else sqlite3.SQLITE_DENY


class SQLiteManager:
    def __init__(self) -> None:
        self.conn = sqlite3.connect(":memory:", check_same_thread=False)
        self.column_map: dict[str, str] = {}

    def load_dataframe(self, df: pd.DataFrame) -> None:
        safe, self.column_map = sql_safe_columns(df)
        safe.to_sql(TABLE_NAME, self.conn, if_exists="replace", index=False)
        self.conn.commit()

    def get_schema(self) -> pd.DataFrame:
        rows = self.conn.execute(f'PRAGMA table_info("{TABLE_NAME}")').fetchall()
        reverse = {new: old for old, new in self.column_map.items()}
        return pd.DataFrame(
            [(r[1], r[2] or "TEXT", reverse.get(r[1], r[1])) for r in rows],
            columns=["sql_column", "sql_type", "original_name"],
        )

    def run_query(self, sql: str, max_rows: int = MAX_ROWS) -> QueryResult:
        cleaned = validate_query(sql)
        deadline = time.monotonic() + QUERY_TIMEOUT_SECONDS
        started = time.monotonic()
        self.conn.execute("PRAGMA query_only = ON")
        self.conn.set_authorizer(_authorizer)
        self.conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)
        try:
            cursor = self.conn.execute(cleaned)
            columns = [d[0] for d in cursor.description] if cursor.description else []
            rows = cursor.fetchmany(max_rows + 1)
        except sqlite3.DatabaseError as exc:
            message = str(exc)
            if "not authorized" in message:
                raise UnsafeQueryError("That query tries to do more than read data, so it was blocked.") from exc
            if "interrupted" in message:
                raise QueryExecutionError(f"The query took longer than {QUERY_TIMEOUT_SECONDS} seconds and was stopped.") from exc
            raise QueryExecutionError(message) from exc
        finally:
            self.conn.set_progress_handler(None, 0)
            self.conn.set_authorizer(None)
            self.conn.execute("PRAGMA query_only = OFF")

        truncated = len(rows) > max_rows
        data = pd.DataFrame(rows[:max_rows], columns=columns)
        return QueryResult(data=data, truncated=truncated, seconds=time.monotonic() - started)

    def close(self) -> None:
        try:
            self.conn.close()
        except sqlite3.Error:
            pass
