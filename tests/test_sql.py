import pandas as pd
import pytest

from database.sql_guard import UnsafeQueryError, validate_query
from database.sqlite_manager import QueryExecutionError, SQLiteManager, sql_safe_columns


@pytest.fixture
def manager(sales):
    m = SQLiteManager()
    m.load_dataframe(sales)
    yield m
    m.close()


@pytest.mark.parametrize(
    "query",
    [
        "SELECT * FROM data",
        "select count(*) from data;",
        "  WITH t AS (SELECT region FROM data) SELECT * FROM t  ",
        "SELECT replace(region, 'a', 'b') FROM data",
        "SELECT 'DROP TABLE data' AS text FROM data",
        'SELECT "update" FROM data',
        "SELECT last_update FROM data",
        "SELECT * FROM data -- harmless comment",
    ],
)
def test_safe_queries_pass(query):
    assert validate_query(query)


@pytest.mark.parametrize(
    "query",
    [
        "",
        "   ",
        "DROP TABLE data",
        "DELETE FROM data",
        "UPDATE data SET region = 'x'",
        "INSERT INTO data VALUES (1)",
        "SELECT 1; DROP TABLE data",
        "SELECT 1; SELECT 2",
        "PRAGMA table_info(data)",
        "ATTACH DATABASE 'x.db' AS x",
        "CREATE TABLE t AS SELECT * FROM data",
        "SELECT * FROM data /* unclosed",
        "SELECT 'unclosed FROM data",
        "/* hide */ DROP TABLE data",
        "WITH x AS (SELECT 1) DELETE FROM data",
        "select load_extension('evil')",
        "x" * 6000,
    ],
)
def test_unsafe_queries_are_blocked(query):
    with pytest.raises(UnsafeQueryError):
        validate_query(query)


def test_query_runs_and_matches_pandas(manager, sales):
    result = manager.run_query("SELECT COUNT(*) AS n, ROUND(SUM(revenue), 2) AS total FROM data")
    assert result.data.iloc[0]["n"] == len(sales)
    assert abs(result.data.iloc[0]["total"] - round(sales["revenue"].sum(), 2)) < 0.01


def test_row_limit_is_enforced(manager):
    result = manager.run_query("SELECT * FROM data", max_rows=50)
    assert len(result.data) == 50 and result.truncated


def test_data_cannot_be_modified_even_if_validator_is_bypassed(manager, sales):
    # Layers 2 and 3: call the connection the way run_query does, skipping the text validator.
    import sqlite3

    from database.sqlite_manager import _authorizer

    manager.conn.execute("PRAGMA query_only = ON")
    manager.conn.set_authorizer(_authorizer)
    with pytest.raises(sqlite3.DatabaseError):
        manager.conn.execute("DELETE FROM data")
    with pytest.raises(sqlite3.DatabaseError):
        manager.conn.execute("DROP TABLE data")
    manager.conn.set_authorizer(None)
    manager.conn.execute("PRAGMA query_only = OFF")
    assert manager.conn.execute("SELECT COUNT(*) FROM data").fetchone()[0] == len(sales)


def test_bad_sql_gives_friendly_error(manager):
    with pytest.raises(QueryExecutionError):
        manager.run_query("SELECT nonexistent_column FROM data")
    with pytest.raises(QueryExecutionError):
        manager.run_query("SELECT * FROM missing_table")


def test_runaway_query_is_stopped(manager, monkeypatch):
    monkeypatch.setattr("database.sqlite_manager.QUERY_TIMEOUT_SECONDS", 1)
    with pytest.raises(QueryExecutionError, match="longer than"):
        manager.run_query("WITH RECURSIVE r(n) AS (SELECT 1 UNION ALL SELECT n + 1 FROM r) SELECT COUNT(*) FROM r")


def test_manager_is_usable_after_a_failed_query(manager):
    with pytest.raises(UnsafeQueryError):
        manager.run_query("DROP TABLE data")
    assert manager.run_query("SELECT COUNT(*) AS n FROM data").data.iloc[0]["n"] > 0


def test_column_names_are_made_sql_safe():
    df = pd.DataFrame(columns=["Order Date", "Revenue ($)", "2024 sales", "a", "A", ""])
    safe, mapping = sql_safe_columns(df)
    names = list(safe.columns)
    assert len({n.lower() for n in names}) == len(names)
    assert all(n.replace("_", "").isalnum() and not n[0].isdigit() for n in names)


def test_schema_maps_back_to_original_names():
    m = SQLiteManager()
    m.load_dataframe(pd.DataFrame({"Order Date": ["2024-01-01"], "Net $": [5]}))
    schema = m.get_schema()
    assert list(schema["original_name"]) == ["Order Date", "Net $"]
    assert m.run_query("SELECT Order_Date FROM data").data.iloc[0, 0] == "2024-01-01"
    m.close()
