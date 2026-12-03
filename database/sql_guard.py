"""SQL safety gate. Only a single read-only SELECT query is ever allowed through.

This is the first of three layers of protection:
  1. this validator (text checks),
  2. SQLite's authorizer (blocks anything but reading),
  3. a read-only connection mode plus a time limit (see sqlite_manager.py).
"""

from __future__ import annotations

import re

MAX_QUERY_LENGTH = 5000

BLOCKED_KEYWORDS = [
    "insert", "update", "delete", "drop", "alter", "create", "truncate", "attach", "detach",
    "pragma", "vacuum", "reindex", "analyze", "begin", "commit", "rollback", "savepoint",
    "release", "load_extension",
]
_BLOCKED = re.compile(r"\b(" + "|".join(BLOCKED_KEYWORDS) + r")\b", re.IGNORECASE)


class UnsafeQueryError(ValueError):
    """The query was rejected. The message explains why, in plain language."""


def _strip_quoted_and_comments(sql: str) -> str:
    """Remove comments and blank out quoted text, so keywords inside strings or names are ignored."""
    out: list[str] = []
    i, n = 0, len(sql)
    while i < n:
        ch = sql[i]
        if sql.startswith("--", i):
            end = sql.find("\n", i)
            i = n if end == -1 else end
            out.append(" ")
        elif sql.startswith("/*", i):
            end = sql.find("*/", i + 2)
            if end == -1:
                raise UnsafeQueryError("A comment in the query was never closed.")
            i = end + 2
            out.append(" ")
        elif ch in ("'", '"', "`"):
            end = i + 1
            while True:
                end = sql.find(ch, end)
                if end == -1:
                    raise UnsafeQueryError("A quote in the query was never closed.")
                if sql.startswith(ch * 2, end):  # doubled quote = escaped quote
                    end += 2
                    continue
                break
            i = end + 1
            out.append(f"{ch}{ch}")
        elif ch == "[":
            end = sql.find("]", i)
            if end == -1:
                raise UnsafeQueryError("A bracket in the query was never closed.")
            i = end + 1
            out.append("[]")
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def validate_query(sql: str) -> str:
    """Return the cleaned query (no trailing semicolon) or raise UnsafeQueryError."""
    if not sql or not sql.strip():
        raise UnsafeQueryError("Enter a SQL query first.")
    if len(sql) > MAX_QUERY_LENGTH:
        raise UnsafeQueryError(f"The query is too long (maximum {MAX_QUERY_LENGTH} characters).")

    skeleton = _strip_quoted_and_comments(sql).strip().rstrip(";").strip()
    if not skeleton:
        raise UnsafeQueryError("The query is empty after removing comments.")
    if ";" in skeleton:
        raise UnsafeQueryError("Only one statement can be run at a time. Remove the extra semicolon.")
    if not re.match(r"^(select|with)\b", skeleton, re.IGNORECASE):
        raise UnsafeQueryError("Only SELECT queries are allowed. The query must start with SELECT or WITH.")
    match = _BLOCKED.search(skeleton)
    if match:
        raise UnsafeQueryError(f"'{match.group(1).upper()}' is not allowed. This lab is read-only: you can look at data but not change it.")

    return sql.strip().rstrip(";").strip()
