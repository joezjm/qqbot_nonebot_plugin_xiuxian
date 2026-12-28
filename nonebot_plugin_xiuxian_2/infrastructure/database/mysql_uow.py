"""MySQL implementation of ``DatabaseUnitOfWork``.

Same contract as the legacy engine class it replaces: entering opens a transaction,
leaving without an exception commits, leaving with one rolls back, ``commit()``
commits early (for post-transaction effects), ``savepoint()`` gives a nested
rollback point, and ``attach_database`` brings a second schema into the same
transaction.

Differences the code relies on, and how they are preserved:

* ``immediate=True`` asked legacy engine for the database-wide write lock. MySQL has
  row locks, so the same serialization is taken explicitly with a named lock
  (``GET_LOCK``) per schema, in sorted order so two multi-schema transactions
  cannot deadlock on the locks themselves. Named locks survive ``COMMIT``
  (verified in step 0), so they are released in ``__exit__``.
* MySQL DDL commits implicitly (verified in step 0). This class issues no
  DDL at all: it only selects a schema with ``USE``, always *before* the
  transaction starts, and a schema that does not exist fails there.
* Parameters bind as ``?`` through a prepared cursor. Values beyond
  ``DECIMAL(65,0)`` are refused client side first: the driver raises an
  unspecific ``SystemError`` for them (verified in step 0).
"""

from __future__ import annotations

import math
import re
import threading
import weakref
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterator, Mapping

from ...core.errors import DomainError
from . import mysql_compat as compat
from . import mysql_functions, mysql_rewrite
from .mysql_settings import BASE_SCHEMAS, MySQLNotConfigured, pool_size, read_settings, schema_for, schema_name

# MySQL error codes. The first two mean "database is busy", like SQLITE_BUSY.
ER_LOCK_WAIT_TIMEOUT = 1205
ER_DEADLOCK = 1213
ER_BAD_DB_ERROR = 1049
ER_SIGNAL_EXCEPTION = 1644

WRITE_LOCK_PREFIX = "xiuxian:write:"

# PRAGMA settings that only tune the SQLite connection. On MySQL they have no
# counterpart and are accepted as no-ops; anything not listed is rejected.
_IGNORED_PRAGMAS = frozenset(
    {"foreign_keys", "busy_timeout", "synchronous", "temp_store", "cache_size",
     "page_size", "page_count", "journal_mode", "wal_checkpoint", "optimize", "analysis_limit"}
)

_decimal_max = 10 ** 65 - 1
_INT64_MAX = 2 ** 63 - 1
_INT64_MIN = -(2 ** 63)
# A decimal bind carries at most 35 integer digits. Above it the server clamps
# the value silently (1e300 came back as 1e65), so such a float is refused.
_exact_float_limit = 10 ** 35


class DDLNotAllowedError(RuntimeError):
    """A schema change was requested inside a unit of work.

    On MySQL, DDL commits the current transaction implicitly and cannot be
    rolled back, so tables, columns and indexes are created by the migration
    step only. The existing "ensure table / ensure column" code paths are
    no-ops when the object already exists; when it is missing this error says
    so instead of silently committing whatever the transaction had done.
    """


class MySQLOperationalError(Exception):
    """A locked or unreachable server; the analogue of ``sqlite3.OperationalError``."""

    def __init__(self, message: str, errno: int) -> None:
        super().__init__(message)
        self.errno = errno


class _Row(tuple):
    """A result row that is both indexable and ``dict(row)``-able (like sqlite3.Row)."""

    _keys: tuple[str, ...]

    def __new__(cls, values, keys) -> "_Row":
        row = tuple.__new__(cls, values)
        row._keys = tuple(keys)
        return row

    def keys(self) -> tuple[str, ...]:
        return self._keys

    def __getitem__(self, item):
        if isinstance(item, str):
            return tuple.__getitem__(self, self._keys.index(item))
        return tuple.__getitem__(self, item)


def _text_value(value):
    """A text column of the binary protocol as ``str``.

    The prepared cursor leaves a string column's value as ``bytes`` when BINARY
    is the column's only flag (the driver compares the flags with ``==``): a
    nullable, unindexed ``utf8mb4_bin`` VARCHAR. NOT NULL, key and TEXT columns
    carry another flag and the driver decodes them. No schema has a binary
    column, so such a value is text; the message panel's session list failed to
    serialize with ``Object of type bytes is not JSON serializable``. A value
    that is not valid UTF-8 is returned as the driver gave it.
    """
    if isinstance(value, (bytes, bytearray)):
        try:
            return bytes(value).decode("utf-8")
        except UnicodeDecodeError:
            return value
    return value


class _NoopCursor:
    """What a statement that needs no server round trip returns."""

    rowcount = 0
    lastrowid = 0

    def fetchone(self):
        return None

    def fetchall(self):
        return []

    def close(self) -> None:
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> bool:
        return False


def _normalize_rowcount(cursor, normalize_count: bool) -> int | None:
    """The affected-row count the same statement reports on legacy engine.

    A statement that returns rows reports -1 (the driver says 1). For an
    upsert or a replace legacy engine counts one row whether it inserted or updated;
    MySQL reports 2 on update and 0 when nothing changed.
    """
    if getattr(cursor, "description", None) is not None:
        return -1
    if normalize_count:
        return 1 if cursor.rowcount > 0 else cursor.rowcount
    return None


def _wrap(cursor, rowcount: int | None = None, rows: list | None = None):
    """Proxy over a driver cursor so rows behave like ``sqlite3.Row``.

    ``rowcount`` overrides the driver's count when the rewritten statement
    reports affected rows differently from legacy engine. ``rows`` are the already
    fetched result rows (see ``MySQLUnitOfWork.execute``).
    """

    keys = tuple(getattr(cursor, "column_names", ()) or ())
    buffered = None if rows is None else list(rows)
    position = [0]

    class _Cursor:
        def fetchone(self):
            if buffered is not None:
                if position[0] >= len(buffered):
                    return None
                values = buffered[position[0]]
                position[0] += 1
            else:
                values = cursor.fetchone()
            return None if values is None else _Row(values, keys)

        def fetchall(self):
            if buffered is not None:
                rest = buffered[position[0]:]
                position[0] = len(buffered)
                return [_Row(values, keys) for values in rest]
            return [_Row(values, keys) for values in cursor.fetchall()]

        def fetchmany(self, size=None):
            if buffered is not None:
                end = len(buffered) if size is None else position[0] + size
                part = buffered[position[0]:end]
                position[0] += len(part)
                return [_Row(values, keys) for values in part]
            return [_Row(values, keys) for values in cursor.fetchmany(size)]

        def __getattr__(self, item):
            return getattr(cursor, item)

        def __iter__(self):
            return iter(self.fetchall())

        def close(self) -> None:
            cursor.close()

        def __enter__(self):
            return self

        def __exit__(self, *exc) -> bool:
            cursor.close()
            return False

    proxy = _Cursor()
    # The legacy connection may return a pooled session immediately after a
    # SELECT. Keep cursor metadata on the result proxy, not on a closed driver
    # cursor (many game reads use cursor.description to map columns).
    proxy.description = getattr(cursor, "description", None)
    proxy.lastrowid = getattr(cursor, "lastrowid", 0)
    proxy.rowcount = cursor.rowcount if rowcount is None else rowcount
    return proxy


def _noop():
    return _wrap(_NoopCursor())


def _fetched(rows: list) -> "_Fetched":
    """A cursor over rows that were produced by a compatibility rewrite.

    Works both for ``query_one/query_all`` (which fetch from it) and for code
    that calls ``execute(...)`` and fetches itself.
    """
    return _Fetched(rows)


class _Fetched:
    def __init__(self, rows: list) -> None:
        self._rows = rows
        self.rowcount = len(rows)
        self.lastrowid = 0

    def _row(self, values: dict) -> _Row:
        return _Row(list(values.values()), list(values.keys()))

    def fetchone(self):
        return self._row(self._rows[0]) if self._rows else None

    def fetchall(self):
        return [self._row(row) for row in self._rows]

    def fetchmany(self, size=None):
        return self.fetchall()[: size or len(self._rows)]

    def __iter__(self):
        return iter(self.fetchall())

    def close(self) -> None:
        return None

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> bool:
        return False


class _SessionCursor:
    """legacy engine-style cursor over an open unit of work.

    Statements go through ``MySQLUnitOfWork.execute`` so the legacy engine dialect
    (``?`` parameters, ``sqlite_master``, ``INSERT OR ...``) is rewritten the
    same way it is for ``uow.execute``; a raw driver cursor would not be.
    """

    def __init__(self, unit) -> None:
        self._unit = unit
        self._result = None

    def execute(self, sql: str, params: Any = ()) -> "_SessionCursor":
        self._result = self._unit.execute(sql, params)
        return self

    def executemany(self, sql: str, params: Any) -> "_SessionCursor":
        self._result = self._unit.executemany(sql, params)
        return self

    def __getattr__(self, item):
        return getattr(self._result, item)


class _Session:
    """The object exposed as ``uow.connection``: commit/rollback on the transaction.

    Presenters of read repositories receive this object in place of the
    ``sqlite3.Connection`` they would get on legacy engine, so it also offers
    ``cursor()``; the rows it returns are ``sqlite3.Row``-like already.
    """

    def __init__(self, cnx, unit=None) -> None:
        self.cnx = cnx
        # A weak reference: the unit owns this session. A strong one would make
        # a unit/session reference cycle, and a cycle is only collected by the
        # cyclic GC, so an abandoned unit would keep its session and locks.
        self._unit_ref = weakref.ref(unit) if unit is not None else None
        self.row_factory = None

    @property
    def _unit(self):
        return self._unit_ref() if self._unit_ref is not None else None

    def cursor(self) -> _SessionCursor:
        return _SessionCursor(self._unit)

    def commit(self) -> None:
        self.cnx.commit()

    def rollback(self) -> None:
        self.cnx.rollback()

    @property
    def in_transaction(self) -> bool:
        return bool(self.cnx.in_transaction)

    def close(self) -> None:
        return None


def business_refusal(exc: BaseException) -> Exception | None:
    """The ``DomainError`` a stored-function refusal stands for, or ``None``.

    The legacy engine functions raise ``currency_precision_unavailable`` with the
    reason, field and subject; the MySQL functions ``SIGNAL`` the same
    information in the message and it is restored here, so that a known
    rejection keeps its specific reason all the way to the player's reply.
    """
    if getattr(exc, "errno", None) != ER_SIGNAL_EXCEPTION:
        return None
    message = str(getattr(exc, "msg", None) or exc)
    start = message.find(mysql_functions.CURRENCY_SIGNAL)
    if start < 0:
        return None
    field, _, subject = message[start + len(mysql_functions.CURRENCY_SIGNAL):].partition("|")
    field = field.strip()
    if not field:
        return None
    return DomainError(
        "currency_precision_unavailable",
        "currency value is not an exact integer",
        {"reason": f"{field}_invalid_numeric_value", "subject": subject.strip(), "field": field},
    )


def bind_named_params(sql: str, params: Any) -> tuple[str, Any]:
    """Bind legacy engine ``:name`` parameters as positional MySQL prepared values.

    Scan only SQL code, not string literals or comments; repeated names must
    bind the same value each time, just as sqlite3 does.
    """
    if not isinstance(params, Mapping):
        return sql, params
    from .dialect import sql_segments

    names: list[str] = []
    parts = []
    for is_code, segment in sql_segments(sql):
        if is_code:
            segment = re.sub(
                r"(?<![:\w]):([A-Za-z_]\w*)\b",
                lambda match: names.append(match.group(1)) or "?",
                segment,
            )
        parts.append(segment)
    if not names:
        raise ValueError("mapping parameters require named SQL placeholders")
    return "".join(parts), tuple(params[name] for name in names)


def adapt_mysql_params(params: Any) -> Any:
    """Normalize one parameter set for MySQL.

    ``DECIMAL(65,0)`` is the widest exact integer the schema can hold. A larger
    value is refused here with a clear error instead of reaching the server,
    where the driver fails with ``SystemError`` and leaves the connection in an
    unknown state.
    """
    if params is None:
        return ()
    if isinstance(params, Mapping):
        return {key: adapt_mysql_param(value) for key, value in params.items()}
    if isinstance(params, (str, bytes, int, float)):
        return adapt_mysql_param(params)
    return type(params)(adapt_mysql_param(value) for value in params)


def adapt_mysql_param(value: Any) -> Any:
    """Bind one value for a prepared statement.

    The C extension cannot bind a Python int wider than int64 (it fails with
    ``int too big to convert`` and a ``SystemError``), so values between int64
    and ``DECIMAL(65,0)`` are sent as decimal strings, which MySQL converts
    exactly. Anything wider than the widest column is refused before binding.
    """
    if isinstance(value, float):
        return _adapt_float(value)
    if isinstance(value, bool) or not isinstance(value, int):
        return value
    if value > _decimal_max or value < -_decimal_max:
        raise ValueError("numeric value exceeds DECIMAL(65,0) precision")
    if value > _INT64_MAX or value < _INT64_MIN:
        return str(value)
    return value


def _adapt_float(value: float) -> Any:
    """Bind a Python float so MySQL receives all 64 bits of it.

    The driver's prepared cursor sends ``float`` as a 4-byte ``FLOAT``:
    1794219600.123456 reached a DOUBLE column as 1794219648.0, and the
    read-back checks of committed writes then reported a rejected write. A
    ``Decimal`` built from the shortest round-trip text is sent as an exact
    decimal and converted by the server without loss.
    """
    if not math.isfinite(value):
        return value
    if abs(value) >= _exact_float_limit:
        raise ValueError("float value exceeds the exact DOUBLE binding range")
    return Decimal(repr(value))


# ---------------------------------------------------------------------------
# Pool
# ---------------------------------------------------------------------------

_pool_lock = threading.Lock()
_pool = None
_pool_signature: tuple | None = None


def _signature(settings: dict[str, Any]) -> tuple:
    return (
        settings.get("host"), settings.get("port"), settings.get("unix_socket"),
        settings.get("user"), settings.get("option_files"), pool_size(),
    )


def get_pool(settings: dict[str, Any]):
    """One process-wide pool per endpoint; re-created if the endpoint changes."""
    global _pool, _pool_signature
    with _pool_lock:
        if _pool is not None and _pool_signature == _signature(settings):
            return _pool
        from mysql.connector.pooling import MySQLConnectionPool

        options = {
            key: value for key, value in settings.items()
            if key != "get_timeout" and value is not None
        }
        # The application SQL uses ``||`` for concatenation and double quotes
        # for identifiers, exactly as legacy engine does.
        options["sql_mode"] = mysql_rewrite.SESSION_SQL_MODE
        # rowcount of an UPDATE must count matched rows, as in legacy engine, not only
        # rows whose values changed; the repositories guard optimistic writes
        # with ``rowcount != 1`` and a no-op update (e.g. 灵庄结算 with no
        # interest) must not look like a lost race.
        from mysql.connector.constants import ClientFlag

        options["client_flags"] = ClientFlag.get_default() | ClientFlag.FOUND_ROWS
        _pool = MySQLConnectionPool(
            pool_name="xiuxian", pool_size=pool_size(), pool_reset_session=True, **options
        )
        _pool_signature = _signature(settings)
        return _pool


def close_pool() -> None:
    """Forget the pool (tests, backend switch). Connections in use are untouched."""
    global _pool, _pool_signature
    with _pool_lock:
        _pool = None
        _pool_signature = None


def _require_driver() -> None:
    try:
        import mysql.connector  # noqa: F401
    except ImportError as exc:  # pragma: no cover - dependency is declared
        raise MySQLNotConfigured("缺少 MySQL 驱动，请安装 mysql-connector-python") from exc



def _current_version_count(plain, schema: str) -> tuple[int, int]:
    """``(functions at the current version, functions of any version)`` in a schema."""
    plain.execute(
        "SELECT SUM(routine_comment = %s), COUNT(*) FROM information_schema.routines "
        "WHERE routine_schema = %s AND routine_type = 'FUNCTION' "
        "AND (routine_name LIKE 'xiuxian\\_%' OR routine_name IN ('strftime_2'))",
        (mysql_functions.VERSION_COMMENT, schema),
    )
    current, total = plain.fetchone()
    return int(current or 0), int(total or 0)


def functions_installed(cnx, schema: str) -> bool:
    plain = cnx.cursor()
    try:
        current, total = _current_version_count(plain, schema)
        return bool(current) and current == total == len(mysql_functions.statements())
    finally:
        plain.close()


def install_functions(cnx, schema: str) -> None:
    """Create the legacy engine-compatible functions inside ``schema`` when missing.

    A schema whose functions carry another version is rebuilt: dropped and
    created again. DDL: only ever called before a transaction starts
    (entering a unit of work, ``apply_ddl``), never inside one.
    """
    plain = cnx.cursor()
    try:
        wanted = len(mysql_functions.statements())
        current, total = _current_version_count(plain, schema)
        if current == total == wanted:
            return
        plain.execute(f"USE `{schema}`")
        if total:
            for statement in mysql_functions.drop_statements():
                plain.execute(statement)
                plain.fetchall()
        for statement in mysql_functions.statements():
            plain.execute(statement)
            plain.fetchall()
        cnx.commit()
    finally:
        plain.close()


def apply_ddl(database: str | Path, statements: Any) -> None:
    """Run schema statements outside any transaction.

    A unit of work refuses DDL (MySQL commits implicitly on DDL). This helper
    runs statements to completion on its own connection; it selects the schema
    and never creates it.  It is reserved for the schema step and maintenance
    (``OPTIMIZE TABLE``); tests must not call it, because tests never create
    or change tables.
    """
    _require_driver()
    settings = read_settings()
    schema, _ = schema_for(database)
    cnx = get_pool(settings).get_connection()
    try:
        plain = cnx.cursor()
        # The schema exists before the plugin runs; a missing one fails on USE.
        plain.execute(f"USE `{schema}`")
        plain.close()
        install_functions(cnx, schema)
        plain = cnx.cursor()
        plain.execute(f"USE `{schema}`")
        for statement in statements:
            plain.execute(str(statement))
            plain.fetchall()
        cnx.commit()
        plain.close()
    finally:
        try:
            cnx.close()
        except Exception:  # noqa: BLE001 - closing a broken connection
            pass


# ---------------------------------------------------------------------------
# Unit of work
# ---------------------------------------------------------------------------


class MySQLUnitOfWork:
    """Transactional unit of work on one MySQL schema (plus attached ones)."""

    def __init__(
        self,
        database: str | Path,
        *,
        timeout: float = 30,
        immediate: bool = False,
        read_only: bool = False,
        foreign_keys: bool = True,
        require_exists: bool = False,
        query_only: bool = False,
        read_owner=None,
        write_owner=None,
    ) -> None:
        self.database = Path(database)
        self.timeout = timeout
        self.immediate = bool(immediate)
        self.read_only = bool(read_only)
        self.foreign_keys = bool(foreign_keys)
        self.require_exists = bool(require_exists)
        self.query_only = bool(query_only) or read_owner is not None
        if read_owner is not None and not self.read_only:
            raise ValueError("a retained reader requires read_only=True")
        if write_owner is not None and (self.read_only or self.query_only or read_owner is not None):
            raise ValueError("a retained writer requires a writable unit of work")
        self._read_failed = False
        self._last_changes = 0
        self.connection: _Session | None = None
        self.schema, self._catalogued = schema_for(database)
        # ATTACH alias -> real schema, for aliases that are not schema names.
        self._alias_schemas: dict[str, str] = {}
        self._locks: list[str] = []
        self._cursors: list = []
        # Attachments requested before entering take effect when entering
        # (taking a write lock needs the connection, which only exists then).
        self._pending_attachments: list[tuple[str, str]] = []

    # -- lifecycle ---------------------------------------------------------

    def __enter__(self) -> "MySQLUnitOfWork":
        _require_driver()
        settings = read_settings()
        try:
            cnx = get_pool(settings).get_connection()
        except MySQLNotConfigured:
            raise
        except Exception as exc:  # noqa: BLE001 - driver failure or exhausted pool
            raise MySQLOperationalError(str(exc), ER_LOCK_WAIT_TIMEOUT) from exc
        self.connection = _Session(cnx, self)
        try:
            if self.read_only or self.query_only:
                self._use_or_fail(cnx, self.schema)
            else:
                self._ensure_schema(cnx, self.schema)
            # Before the transaction opens: creating functions is DDL.
            install_functions(cnx, self.schema)
            self._acquire_locks([self.schema])
            plain = cnx.cursor()
            plain.execute("START TRANSACTION READ ONLY" if self.read_only else "START TRANSACTION")
            plain.close()
            for alias, path in self._pending_attachments:
                self.attach_database(path, alias)
            self._pending_attachments.clear()
            return self
        except BaseException:
            self._release_all(cnx)
            self.connection = None
            raise

    def __exit__(self, exc_type, exc, traceback) -> bool:
        if self.connection is None:
            return False
        cnx = self.connection.cnx
        try:
            for cursor in self._cursors:
                try:
                    cursor.close()
                except Exception:  # noqa: BLE001 - closing must not mask the real error
                    pass
            self._cursors.clear()
            if exc_type is None:
                cnx.commit()
            else:
                cnx.rollback()
        finally:
            self._release_all(cnx)
            self.connection = None
        return False

    def __del__(self) -> None:
        # A unit that was entered but never exited (a caller that raises
        # before its ``with``, or keeps no reference) holds a pooled session
        # and its named locks. Give both back once the unit is unreachable.
        if getattr(self, "connection", None) is None:
            return
        try:
            self.__exit__(RuntimeError, RuntimeError("unit of work was not exited"), None)
        except Exception:  # noqa: BLE001 - nothing useful to do during cleanup
            pass

    def _release_all(self, cnx) -> None:
        """Release named locks, then give the connection back to the pool."""
        try:
            if self._locks:
                plain = cnx.cursor()
                for name in self._locks:
                    try:
                        plain.execute("SELECT RELEASE_LOCK(%s)", (name,))
                        plain.fetchall()
                    except Exception:  # noqa: BLE001 - a dead session holds no locks
                        pass
                plain.close()
        finally:
            self._locks.clear()
            try:
                cnx.close()  # pooled connections go back to the pool
            except Exception:  # noqa: BLE001 - closing a broken connection
                pass

    def _ensure_schema(self, cnx, schema: str) -> None:
        """Select the schema; it is never created on demand."""
        plain = cnx.cursor()
        plain.execute(f"USE `{schema}`")
        plain.close()

    def _use_or_fail(self, cnx, schema: str) -> None:
        plain = cnx.cursor()
        try:
            plain.execute(f"USE `{schema}`")
        except Exception as exc:  # noqa: BLE001 - classify by driver error code
            if getattr(exc, "errno", None) == ER_BAD_DB_ERROR:
                raise FileNotFoundError(self.database) from exc
            raise
        finally:
            plain.close()

    def _acquire_locks(self, schemas: list[str]) -> None:
        """Take the per-schema write locks; wait up to ``timeout`` seconds.

        Only for writable transactions that asked for ``immediate``. Acquired in
        sorted order so that transactions touching several schemas in different
        orders cannot deadlock on the locks themselves.
        """
        if not self.immediate or self.read_only:
            return
        plain = self.connection.cnx.cursor()
        try:
            for name in sorted({f"{WRITE_LOCK_PREFIX}{schema}" for schema in schemas}):
                if name in self._locks:
                    continue
                plain.execute("SELECT GET_LOCK(%s, %s)", (name, int(max(0, self.timeout))))
                (granted,) = plain.fetchone()
                if granted is None or int(granted) != 1:
                    raise MySQLOperationalError("database is locked", ER_LOCK_WAIT_TIMEOUT)
                self._locks.append(name)
        finally:
            plain.close()

    # -- API ---------------------------------------------------------------

    @property
    def database_identity(self) -> tuple[str, int, int]:
        return (f"mysql://{self.schema}", 0, 0)

    @property
    def has_bound_database_identity(self) -> bool:
        return True

    def _conn(self) -> _Session:
        if self.connection is None:
            raise RuntimeError("unit of work is not active")
        return self.connection

    def commit(self) -> None:
        try:
            self._conn().commit()
        except BaseException:
            self._read_failed = True
            raise

    def _rewrite(self, sql: str) -> str:
        """``guishi_trade.x`` -> ``trade_data.x`` for aliases that are not schemas.

        the legacy engine's fixed ``main``/``temp`` qualifiers stand for the current schema
        as well (see ``_resolve``).  They must be rewritten here too: MySQL has
        no ``main`` database, and through a prepared statement that reports as a
        misleading ``2006 MySQL server has gone away`` instead of ``1049``.
        """
        changes = {a: s for a, s in self._alias_schemas.items() if a != s}
        changes.update({a: target for a in ("main", "temp") if (target := self._resolve(a)) != a})
        # A schema prefix (the test schemas) also applies to base names written
        # in the SQL itself (``player_data.statistics``) when no alias covers them.
        for base in BASE_SCHEMAS:
            target = schema_name(base)
            if target != base and base not in self._alias_schemas:
                changes[base] = target
        if not changes:
            return sql
        from .dialect import sql_segments

        out = []
        for is_code, text in sql_segments(str(sql)):
            if is_code:
                for alias, schema in changes.items():
                    text = re.sub(rf"(?<![\w`]){re.escape(alias)}\.", f"`{schema}`.", text)
            out.append(text)
        return "".join(out)

    def _attach(self, sql: str, params: Any) -> None:
        # ``ATTACH DATABASE ? AS "alias"``; the parameter is the database path.
        match = re.search(r"AS\s+\"?([A-Za-z_][\w]*)\"?\s*$", str(sql).strip(), re.IGNORECASE)
        if match is None:
            raise ValueError("invalid attachment alias")
        alias = match.group(1)
        target = params[0] if isinstance(params, (tuple, list)) and params else params
        schema, _ = schema_for(target)
        self._alias_schemas[alias] = schema
        if not self.read_only:
            self._acquire_locks([schema])
            if self.immediate:
                # The transaction is open already; creating the schema here
                # would commit it implicitly, so only an existing one is usable.
                self._require_schema(schema)

    def _require_schema(self, schema: str) -> None:
        plain = self.connection.cnx.cursor()
        plain.execute(
            "SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME = %s",
            (schema,),
        )
        (found,) = plain.fetchone()
        plain.close()
        if not found:
            raise FileNotFoundError(schema)

    # -- legacy engine-statement compatibility (see mysql_compat.py) ----------------

    def _resolve(self, qualifier: str | None) -> str:
        """Schema for a qualifier in a statement: none = current, else alias.

        ``main`` is the legacy engine's fixed name for the database the connection was
        opened on, and ``temp`` for its scratch database: both stand for the
        current schema here (an ATTACH alias of the same name still wins).
        """
        if not qualifier:
            return self.schema
        if qualifier in self._alias_schemas:
            return self._alias_schemas[qualifier]
        if qualifier.lower() in {"main", "temp"}:
            return self.schema
        return schema_name(qualifier)

    def _rows(self, sql: str, params: Any) -> list[dict]:
        plain = self._conn().cnx.cursor()
        try:
            plain.execute(sql, params)
            rows = plain.fetchall()
            names = tuple(getattr(plain, "column_names", ()) or ())
            return [dict(zip(names, row)) for row in rows]
        finally:
            plain.close()

    def _pragma(self, sql: str):
        info = compat.table_info(sql, self.schema)
        if info is not None:
            rows = self._rows(compat.table_info_sql(info), (self._resolve(info.schema), info.table))
            return _fetched(rows)
        index = compat.index_pragma(sql, self.schema)
        if index is not None:
            statement, parameters = compat.index_pragma_sql(index)
            # ``main`` / ``temp`` and ATTACH aliases stand for the current schema.
            schema = self._resolve(index.schema)
            if len(parameters) == 2:
                bound = (schema, parameters[1])
            else:
                bound = (schema, parameters[1], schema, parameters[3])
            rows = self._rows(statement, bound)
            return _fetched(rows)
        schema_version = re.fullmatch(
            r'\s*PRAGMA\s+(?:(?P<schema>[A-Za-z_]\w*)\s*\.\s*)?schema_version\s*;?\s*',
            sql, flags=re.IGNORECASE,
        )
        if schema_version is not None:
            # The installed MySQL DDL is immutable from request transactions;
            # schema_version is used only as a stable schema-cache key.
            self._resolve(schema_version.group("schema"))
            return _fetched([{"schema_version": 1}])
        name = compat.pragma_setting(sql)
        if name in _IGNORED_PRAGMAS:
            # Connection tuning that has no MySQL counterpart; journal_mode is
            # answered so callers that read it keep working.
            if name == "journal_mode":
                return _fetched([{"journal_mode": "wal"}])
            if name == "wal_checkpoint":
                return _fetched([{"busy": 0, "log": 0, "checkpointed": 0}])
            return _fetched([])
        raise NotImplementedError(f"PRAGMA is SQLite-only and not supported: {sql.strip()[:60]}")

    def _ensure_object(self, kind: str, target, sql: str):
        """No-op when the schema object exists; refuse when it does not.

        Never runs DDL: MySQL would commit the open transaction implicitly.
        """
        schema = self._resolve(target.schema)
        if kind == "table":
            exists = self._rows(
                "SELECT 1 AS x FROM information_schema.tables WHERE table_schema = %s AND table_name = %s",
                (schema, target.table),
            )
            missing = f"table {schema}.{target.table}"
        elif kind == "column":
            exists = self._rows(
                "SELECT 1 AS x FROM information_schema.columns WHERE table_schema = %s "
                "AND table_name = %s AND column_name = %s",
                (schema, target.table, target.column),
            )
            missing = f"column {schema}.{target.table}.{target.column}"
        else:
            exists = self._rows(
                "SELECT 1 AS x FROM information_schema.statistics WHERE table_schema = %s "
                "AND table_name = %s AND index_name = %s",
                (schema, target.table, target.index),
            )
            missing = f"index {target.index} on {schema}.{target.table}"
            if not exists and compat.index_is_expression_only(sql) and self._rows(
                "SELECT 1 AS x FROM information_schema.tables WHERE table_schema = %s AND table_name = %s",
                (schema, target.table),
            ):
                # Not generated on MySQL (see compat.index_is_expression_only).
                return _noop()
        if exists:
            return _noop()
        raise DDLNotAllowedError(
            f"{missing} does not exist; on MySQL the schema is created only by the "
            f"migration step (refused inside a unit of work): {sql.strip()[:80]}"
        )

    def _ensure_trigger(self, target, sql: str):
        """Triggers are created by the schema step, like tables and indexes."""
        schema = self._resolve(target.schema)
        exists = self._rows(
            "SELECT 1 AS x FROM information_schema.triggers WHERE trigger_schema = %s AND trigger_name = %s",
            (schema, target.name),
        )
        if target.drop:
            if not exists and target.if_exists:
                return _noop()
            if not exists:
                raise DDLNotAllowedError(f"trigger {schema}.{target.name} does not exist: {sql.strip()[:80]}")
            raise DDLNotAllowedError(
                "schema changes are made by the migration step only, never inside a "
                f"unit of work: {sql.strip()[:80]}"
            )
        if exists:
            return _noop()
        raise DDLNotAllowedError(
            f"trigger {schema}.{target.name} does not exist; on MySQL the schema is created only by the "
            f"migration step (refused inside a unit of work): {sql.strip()[:80]}"
        )

    def execute(self, sql: str, params: Any = ()):
        text = str(sql)
        head = text.lstrip().upper()
        changes = re.fullmatch(
            r"\s*SELECT\s+changes\(\)(?:\s+AS\s+(?P<alias>[A-Za-z_]\w*))?\s*;?\s*",
            text, re.IGNORECASE,
        )
        if changes is not None:
            self._conn()
            if params:
                raise ValueError("changes() does not accept parameters")
            return _fetched([{changes.group("alias") or "changes()": self._last_changes}])
        # Transaction-control statements the legacy engine path issues are already
        # handled by the unit of work itself.
        if head.startswith("PRAGMA"):
            return self._pragma(text)
        return self._installed_schema_ddl(sql, params)

    def _installed_schema_ddl(self, sql, params: Any):
        text = str(sql)
        """Schema statements of installed schemas, then the plain statement path."""
        target = compat.create_table(text)
        if target is not None:
            return self._ensure_object("table", target, text)
        index = compat.create_index(text)
        if index is not None:
            return self._ensure_object("index", index, text)
        column = compat.alter_add(text)
        if column is not None:
            return self._ensure_object("column", column, text)
        trigger = compat.trigger_statement(text)
        if trigger is not None:
            return self._ensure_trigger(trigger, text)
        if compat.is_ddl(text):
            raise DDLNotAllowedError(
                "schema changes are made by the migration step only, never inside a "
                f"unit of work: {text.strip()[:80]}"
            )
        return self._plain_statement(sql, params)

    def _plain_statement(self, sql, params: Any):
        text = str(sql)
        head = text.lstrip().upper()
        if compat.catalog_table_target(text):
            text = compat.rewrite_master_catalog(text, self.schema, self._resolve)
        # legacy engine-only functions and insert forms become their MySQL forms.
        text, upsert = mysql_rewrite.rewrite(text)
        if head.startswith("DETACH DATABASE"):
            return _noop()
        if head == "BEGIN" or head.startswith("BEGIN IMMEDIATE"):
            return _noop()
        if head in {"COMMIT", "END", "END TRANSACTION"}:
            self.commit()
            return _noop()
        if head == "ROLLBACK" or head == "ROLLBACK TRANSACTION":
            self._conn().rollback()
            return _noop()
        if head.startswith("ATTACH DATABASE"):
            self._attach(sql, params)
            return _noop()
        sql = self._rewrite(text)
        sql, params = bind_named_params(sql, params)
        rows = None
        try:
            cursor = self._conn().cnx.cursor(prepared=True)
            self._cursors.append(cursor)
            cursor.execute(sql, adapt_mysql_params(params))
            if cursor.description is not None:
                # MySQL streams a result and evaluates the select list while
                # the rows are sent, so a refusal raised by a function would
                # surface only on the first fetch (and an unread result would
                # break the next statement and the commit). Read it all now:
                # errors appear where the statement ran, as they do on legacy engine.
                rows = [tuple(_text_value(value) for value in row) for row in cursor.fetchall()]
        except BaseException as exc:
            self._read_failed = True
            refusal = business_refusal(exc)
            if refusal is not None:
                raise refusal from exc
            raise
        rowcount = _normalize_rowcount(cursor, upsert)
        if cursor.description is None and head.startswith(("INSERT", "REPLACE", "UPDATE", "DELETE")):
            self._last_changes = cursor.rowcount if rowcount is None else rowcount
        return _wrap(cursor, rowcount, rows)

    def executemany(self, sql: str, params: Any):
        sql, _ = mysql_rewrite.rewrite(str(sql))
        sql = self._rewrite(sql)
        try:
            cursor = self._conn().cnx.cursor(prepared=True)
            self._cursors.append(cursor)
            cursor.executemany(sql, [adapt_mysql_params(row) for row in params])
        except BaseException as exc:
            self._read_failed = True
            refusal = business_refusal(exc)
            if refusal is not None:
                raise refusal from exc
            raise
        return _wrap(cursor)

    def query_one(self, sql: str, params: Any = ()) -> Mapping[str, Any] | None:
        row = self.execute(sql, params).fetchone()
        return dict(row) if row is not None else None

    def query_all(self, sql: str, params: Any = ()) -> list[Mapping[str, Any]]:
        return [dict(row) for row in self.execute(sql, params).fetchall()]

    def attach_database(self, database: str | Path, schema: str, *, read_only: bool = False) -> None:
        """Bring a catalogued secondary database into this transaction."""
        target_schema, _ = schema_for(database)
        self._alias_schemas[schema] = target_schema
        if self.connection is None:
            self._pending_attachments.append((schema, database))
            return
        if not self.read_only and self.immediate:
            self._acquire_locks([target_schema])
        # A transaction is already open here, so the functions of the attached
        # schema must have been installed by the migration (or apply_ddl).
        if not functions_installed(self.connection.cnx, target_schema):
            raise DDLNotAllowedError(
                f"legacy engine-compatible functions are not installed in schema {target_schema}; "
                "run the migration step first"
            )

    def detach_database(self, schema: str) -> None:
        self._alias_schemas.pop(schema, None)

    @contextmanager
    def savepoint(self, name: str = "nested") -> Iterator[None]:
        safe = "".join(char if char.isalnum() or char == "_" else "_" for char in name)
        plain = self._conn().cnx.cursor()
        try:
            plain.execute(f"SAVEPOINT `{safe}`")
            try:
                yield
            except BaseException:
                plain.execute(f"ROLLBACK TO SAVEPOINT `{safe}`")
                plain.execute(f"RELEASE SAVEPOINT `{safe}`")
                raise
            plain.execute(f"RELEASE SAVEPOINT `{safe}`")
        finally:
            plain.close()


__all__ = [
    "DDLNotAllowedError",
    "apply_ddl",
    "MySQLOperationalError",
    "MySQLUnitOfWork",
    "adapt_mysql_param",
    "adapt_mysql_params",
    "business_refusal",
    "close_pool",
    "get_pool",
]
