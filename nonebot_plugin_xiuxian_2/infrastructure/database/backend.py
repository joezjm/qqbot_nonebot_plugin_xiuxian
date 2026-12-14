"""Connection helpers of the MySQL storage backend.

MySQL is the only engine.  The names ``connect``/``transaction``/``query_*`` keep
the shape the legacy adapters call; a logical database name (historically a
legacy engine file name such as ``xiuxian.db``) selects the MySQL schema through
``mysql_settings.schema_for``.  Nothing here opens or reads a file.
"""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterable, Iterator

from mysql.connector import Error as _MySQLError
from mysql.connector import DatabaseError, DataError, IntegrityError, OperationalError, ProgrammingError

from .mysql_settings import (
    GAME_DATA,
    IMPART_DATA,
    MESSAGE_DATA,
    PLAYER_DATA,
    TRADE_DATA,
    read_settings,
    schema_for,
)

# Schema names come from ``schemas.json`` through ``mysql_settings``; code
# writes them as ``f"... FROM {db_backend.PLAYER_DATA}.statistics ..."``. They
# are the base names: the unit of work puts the schema prefix (the test
# schemas) in front of them.
__all__ = ["GAME_DATA", "PLAYER_DATA", "TRADE_DATA", "IMPART_DATA", "MESSAGE_DATA"]
from .mysql_uow import MySQLOperationalError, get_pool

Error = _MySQLError
OperationalError = OperationalError
IntegrityError = IntegrityError
DatabaseError = DatabaseError
DataError = DataError
ProgrammingError = ProgrammingError


class Row:
    """Marker accepted by ``connection.row_factory``; MySQL rows are name-mapped by the unit of work."""


Connection = Any


BACKEND_NAME = "mysql"


def get_database_backend() -> str:
    """The storage backend; always ``mysql``."""
    return BACKEND_NAME


def get_active_database_backend() -> str:
    return BACKEND_NAME


def initialize_backend(force: bool = False) -> str:
    """Validate the MySQL settings once; a missing configuration fails loudly."""
    read_settings()
    return BACKEND_NAME


def schema_name(database: str | Path) -> str:
    """The MySQL schema of a logical database."""
    return schema_for(database)[0]


def schema_exists(schema: str) -> bool:
    cnx = get_pool(read_settings()).get_connection()
    try:
        cursor = cnx.cursor()
        try:
            cursor.execute("SELECT 1 FROM information_schema.schemata WHERE schema_name = %s", (schema,))
            return cursor.fetchone() is not None
        finally:
            cursor.close()
    finally:
        cnx.close()


def database_exists(database: str | Path) -> bool:
    return schema_exists(schema_for(database)[0])


def storage_errors() -> tuple[type[BaseException], ...]:
    """Storage exception classes; call sites write ``except db_backend.storage_errors()``."""
    return (_MySQLError, MySQLOperationalError)


def operational_errors() -> tuple[type[BaseException], ...]:
    """The storage errors that mean "unavailable or not migrated"."""
    return (OperationalError, MySQLOperationalError)


def is_missing_schema_error(exc: BaseException) -> bool:
    """Whether a storage error says a table or column is absent."""
    errno = getattr(exc, "errno", None)
    if errno in {1146, 1049, 1054}:  # ER_NO_SUCH_TABLE, ER_BAD_DB_ERROR, ER_BAD_FIELD_ERROR
        return True
    message = str(exc).casefold()
    return any(
        marker in message
        for marker in ("doesn't exist", "does not exist", "unknown column", "undefined column")
    )


def quote_ident(name: str) -> str:
    return "`" + str(name).replace("`", "``") + "`"


def qualify_ident(schema: str, name: str) -> str:
    return f"{quote_ident(schema)}.{quote_ident(name)}"


def date_expression(value_sql: str) -> str:
    return f"DATE({value_sql})"


def connect(database: str | Path, *args: Any, **kwargs: Any):
    from .mysql_connection import MySQLConnection

    return MySQLConnection(database, *args, **kwargs)


def connect_readonly(database: str | Path, *args: Any, **kwargs: Any):
    from .mysql_connection import MySQLConnection

    return MySQLConnection(database, *args, read_only=True, **kwargs)


@contextmanager
def connection(database: str | Path, *args: Any, row_factory: Any = Row, **kwargs: Any):
    """Short connection for Web/API queries and script tasks."""
    conn = connect(database, *args, **kwargs)
    if row_factory is not None:
        conn.row_factory = row_factory
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(database: str | Path, *args: Any, row_factory: Any = Row, **kwargs: Any):
    """Transaction entry: roll back on error, commit otherwise."""
    conn = connect(database, *args, **kwargs)
    if row_factory is not None:
        conn.row_factory = row_factory
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _row_to_dict(row: Any) -> Any:
    if row is None:
        return None
    try:
        return dict(row)
    except Exception:
        keys = getattr(row, "keys", None)
        if callable(keys):
            return {key: row[key] for key in keys()}
        return row


def query_all(database: str | Path, sql: str, params: Any = None) -> list[Any]:
    with connection(database) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return [_row_to_dict(row) for row in cur.fetchall()]


def query_one(database: str | Path, sql: str, params: Any = None) -> Any:
    with connection(database) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return _row_to_dict(cur.fetchone())


def execute_write(database: str | Path, sql: str, params: Any = None) -> int:
    with transaction(database) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.rowcount


def execute_sql(database: str | Path, sql: str, params: Any = None) -> Any:
    """Queries return a list of dicts; writes return ``{"affected_rows": n}``."""
    with connection(database) as conn:
        with conn.cursor() as cur:
            cur.execute(sql, params)
            if cur.description:
                return [_row_to_dict(row) for row in cur.fetchall()]
            conn.commit()
            return {"affected_rows": cur.rowcount}


def execute_sql_safely(database: str | Path, sql: str, params: Any = None) -> Any:
    try:
        return execute_sql(database, sql, params)
    except Exception as e:
        return {"error": str(e)}


def _pooled():
    return get_pool(read_settings())


def _information_schema_rows(sql: str, params: Iterable[Any]) -> list[tuple[Any, ...]]:
    cnx = _pooled().get_connection()
    try:
        cursor = cnx.cursor()
        try:
            cursor.execute(sql, tuple(params))
            return [tuple(row) for row in cursor.fetchall()]
        finally:
            cursor.close()
    finally:
        cnx.close()


def list_tables(database: str | Path) -> list[str]:
    schema = schema_for(database)[0]
    return [
        row[0]
        for row in _information_schema_rows(
            "SELECT TABLE_NAME FROM information_schema.TABLES "
            "WHERE TABLE_SCHEMA = %s AND TABLE_TYPE = 'BASE TABLE' ORDER BY TABLE_NAME",
            (schema,),
        )
    ]


def table_exists(database: str | Path, table_name: str) -> bool:
    schema = schema_for(database)[0]
    return bool(
        _information_schema_rows(
            "SELECT 1 FROM information_schema.TABLES WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s LIMIT 1",
            (schema, str(table_name)),
        )
    )


def table_info(database: str | Path, table_name: str) -> list[tuple[Any, ...]]:
    """``(cid, name, type, notnull, default, pk)`` rows in declaration order, as the legacy shape."""
    schema = schema_for(database)[0]
    rows = _information_schema_rows(
        "SELECT COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_KEY, ORDINAL_POSITION "
        "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s "
        "ORDER BY ORDINAL_POSITION",
        (schema, str(table_name)),
    )
    return [
        (position - 1, name, column_type, 0 if nullable == "YES" else 1, default, int(key == "PRI"))
        for name, column_type, nullable, default, key, position in rows
    ]


def table_infos(database: str | Path) -> dict[str, list[tuple[Any, ...]]]:
    """``table_info`` rows for every table of a schema, from a single query.

    Reading each table separately costs a round trip and a system-table lookup per
    table; with hundreds of tables that took most of a minute for one page.
    """
    schema = schema_for(database)[0]
    rows = _information_schema_rows(
        "SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, IS_NULLABLE, COLUMN_DEFAULT, COLUMN_KEY, ORDINAL_POSITION "
        "FROM information_schema.COLUMNS WHERE TABLE_SCHEMA = %s "
        "ORDER BY TABLE_NAME, ORDINAL_POSITION",
        (schema,),
    )
    tables: dict[str, list[tuple[Any, ...]]] = {}
    for table, name, column_type, nullable, default, key, position in rows:
        tables.setdefault(str(table), []).append(
            (position - 1, name, column_type, 0 if nullable == "YES" else 1, default, int(key == "PRI"))
        )
    return tables


def index_names(database: str | Path) -> dict[str, set[str]]:
    """Index names of every table of a schema, from a single query.

    Keys and names are lower-cased: callers compare them the way
    ``MySQLConnection.index_exists`` does.
    """
    schema = schema_for(database)[0]
    rows = _information_schema_rows(
        "SELECT TABLE_NAME, INDEX_NAME FROM information_schema.STATISTICS "
        "WHERE TABLE_SCHEMA = %s",
        (schema,),
    )
    indexes: dict[str, set[str]] = {}
    for table, name in rows:
        indexes.setdefault(str(table).lower(), set()).add(str(name).lower())
    return indexes


def column_names(database: str | Path, table_name: str) -> list[str]:
    return [str(row[1]) for row in table_info(database, table_name)]


def column_exists(database: str | Path, table_name: str, column_name: str) -> bool:
    return str(column_name).lower() in {name.lower() for name in column_names(database, table_name)}


def ensure_columns(database: str | Path, table_name: str, columns: dict[str, str]) -> list[str]:
    """Add the missing columns of ``table_name``; returns the added names."""
    added: list[str] = []
    schema = schema_for(database)[0]
    existing = {name.lower() for name in column_names(database, table_name)}
    cnx = _pooled().get_connection()
    cursor = cnx.cursor()
    try:
        cursor.execute(f"USE {quote_ident(schema)}")
        for column_name, definition in columns.items():
            if str(column_name).lower() in existing:
                continue
            cursor.execute(
                f"ALTER TABLE {quote_ident(table_name)} ADD COLUMN {quote_ident(column_name)} {definition}"
            )
            added.append(str(column_name))
        cnx.commit()
    except Exception:
        cnx.rollback()
        raise
    finally:
        cursor.close()
        cnx.close()
    return added
