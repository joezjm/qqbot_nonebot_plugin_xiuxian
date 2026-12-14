"""Shared fixtures of the MySQL-backed test suite.

The suite runs against the dedicated test schemas (``test_game_data`` and the
other four, created by ``scripts/create_test_database.py``) on the same MySQL
instance as the real schemas.  ``XIUXIAN_MYSQL_SCHEMA_PREFIX`` routes every
schema name behind ``test_``; the real schemas are never read or written.

All tests share those tables, so the autouse fixture below empties, before and
after every test, the tables the test file and the feature under it write to.
A guard in ``_empty`` refuses any schema whose name does not carry the prefix.
"""

from __future__ import annotations

# Must be set before the plugin's settings are first read.
import os

os.environ.setdefault("XIUXIAN_MYSQL_SCHEMA_PREFIX", "test_")
# Tests that run the startup hook must not start a thread touching the real store.
os.environ.setdefault("XIUXIAN_STARTUP_DB_WARMUP", "false")

import ast
import pathlib
import re

import pytest

try:
    import mysql.connector
except ImportError:  # pragma: no cover - the connector is a hard dependency
    mysql.connector = None  # type: ignore[assignment]

MYSQL_CONFIGURED = bool(
    mysql.connector is not None
    and os.environ.get("XIUXIAN_MYSQL_USER")
    and (os.environ.get("XIUXIAN_MYSQL_SOCKET") or os.environ.get("XIUXIAN_MYSQL_HOST"))
)
WRITTEN = re.compile(r"\bINSERT\s+(?:OR\s+\w+\s+)?INTO\s+[`\"']?(\w+)", re.IGNORECASE)


MAIN_MODULE = re.compile(r"nonebot_plugin_xiuxian_2((?:\.\w+)+)")
TEST_MODULE = re.compile(r"(?<![\w.])tests(\.\w+)+")
_written_cache: dict[str, set[str]] = {}


# Migration receipts are structural, not test data: startup refuses to run
# when they are missing while the data they describe exists (a live Bot keeps
# writing rows such as NewAPI history).
STRUCTURAL = re.compile(r"migration|schema_version|migration_receipt|legacy_migration", re.IGNORECASE)


def _tables_written_by_code() -> list[tuple[str, str]]:
    """The (schema, table) pairs the plugin's own code inserts into."""
    return sorted(set(_written_tables()))


INSERT_INTO = re.compile(r"\bINSERT\s+(?:OR\s+\w+\s+)?INTO\s+(?:\{\s*(\w+)\s*\}|([\w.]+))")


def _insert_targets(path: pathlib.Path) -> set[str]:
    """Tables a module inserts into, by literal name or by a module constant.

    ``INSERT INTO {NEWAPI_HISTORY_TABLE}(...)`` names its table through a
    constant; without resolving it the table never counts as written and rows
    an earlier test left in it survive into the next test's startup.
    """
    try:
        source = path.read_text(encoding="utf-8")
        tree = ast.parse(source)
    except (OSError, SyntaxError, ValueError):
        return set()
    constants = {
        node.targets[0].id: node.value.value
        for node in tree.body
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name)
        and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
    }
    # implicitly concatenated literals read as one for this scan only
    joined = re.sub(r"[\"']\s*f?[\"']", "", source)
    names: set[str] = set()
    for constant, literal in INSERT_INTO.findall(joined):
        name = literal or constants.get(constant, "")
        # ``INSERT INTO auction_trade.auction_player_upload``: an ATTACH alias
        # or schema before the table; the table is the last part
        name = name.split(".")[-1]
        if name.isidentifier():
            names.add(name)
    return names


def _written_tables() -> dict[str, set[str]]:
    """table -> schemas, for every table the package inserts into."""
    if "all" not in _written_cache:
        names: set[str] = set()
        for path in PACKAGE_ROOT.rglob("*.py"):
            if "__pycache__" not in path.parts:
                names.update(_insert_targets(path))
        located: dict[str, set[str]] = {}
        if names:
            connection = _connect()
            cursor = connection.cursor()
            placeholders = ",".join(["%s"] * len(names))
            cursor.execute(
                "SELECT TABLE_SCHEMA, TABLE_NAME FROM information_schema.TABLES "
                f"WHERE TABLE_SCHEMA IN {SCHEMAS} AND TABLE_NAME IN ({placeholders})",
                tuple(sorted(names)),
            )
            for schema, name in cursor.fetchall():
                located.setdefault(name, set()).add(schema)
            cursor.close()
            connection.close()
        _written_cache["all"] = located
    return _written_cache["all"]


def _package_tables(package: str) -> set[str]:
    """Tables written anywhere under a package path such as ``features/trade``."""
    if package not in _written_cache:
        names: set[str] = set()
        directory = PACKAGE_ROOT / package
        candidates = [PACKAGE_ROOT / (package + ".py")]
        if directory.is_dir():
            candidates += sorted(directory.rglob("*.py"))
        for path in candidates:
            if path.is_file() and "__pycache__" not in path.parts:
                names.update(_insert_targets(path))
        _written_cache[package] = names
    return _written_cache[package]


def _main_modules_of(path: pathlib.Path, seen: set[pathlib.Path]) -> set[str]:
    """Plugin modules a test file imports, directly or through other test modules."""
    found: set[str] = set()
    if path in seen or not path.exists():
        return found
    seen.add(path)
    source = path.read_text(encoding="utf-8")
    found.update(MAIN_MODULE.findall(source))
    for name in TEST_MODULE.findall(source):
        found |= _main_modules_of(TESTS_ROOT / (name.replace(".", "/") + ".py"), seen)
        found |= _main_modules_of(TESTS_ROOT / name.replace(".", "/") / "__init__.py", seen)
    return found


def _tables_written_by(source: str, path: pathlib.Path) -> set[str]:
    """Tables the code under test writes to, narrowed to the feature under test.

    A plugin import ``nonebot_plugin_xiuxian_2.features.trade.x`` covers the
    package ``features/trade``.  Without any plugin import the range is unknown
    and every table the package writes to is cleared.
    """
    modules = _main_modules_of(path, set())
    if not modules:
        return set(_written_tables())
    names: set[str] = set()
    for module in sorted(modules):
        parts = module.split(".")[1:]
        package = "/".join(parts[:2] if len(parts) > 2 else parts)
        names |= _package_tables(package)
    return {name for name in names if not STRUCTURAL.search(name)}


_WRITTEN_BY_CODE: list[tuple[str, str]] | None = None

PACKAGE_ROOT = pathlib.Path(__file__).resolve().parents[1] / "nonebot_plugin_xiuxian_2"
TESTS_ROOT = pathlib.Path(__file__).resolve().parent

INSERT_TABLE = re.compile(r"INSERT\s+(?:OR\s+\w+\s+)?INTO\s+[`\"']?(\w+)", re.IGNORECASE)
BASE_SCHEMAS = ("game_data", "player_data", "trade_data", "impart_data", "message_data")
TEST_PREFIX = os.environ["XIUXIAN_MYSQL_SCHEMA_PREFIX"]
SCHEMAS = tuple(TEST_PREFIX + base for base in BASE_SCHEMAS)


def _is_test_schema(schema: str) -> bool:
    """Only schemas behind the test prefix may be emptied."""
    return bool(TEST_PREFIX) and schema.startswith(TEST_PREFIX) and schema not in BASE_SCHEMAS


def _quote(name: str) -> str:
    return "`" + name.replace("`", "``") + "`"


def _connect():
    settings = {"user": os.environ["XIUXIAN_MYSQL_USER"], "autocommit": True}
    if os.environ.get("XIUXIAN_MYSQL_SOCKET"):
        settings["unix_socket"] = os.environ["XIUXIAN_MYSQL_SOCKET"]
    else:
        settings["host"] = os.environ["XIUXIAN_MYSQL_HOST"]
        settings["port"] = int(os.environ.get("XIUXIAN_MYSQL_PORT", "3306"))
    if "XIUXIAN_MYSQL_PASSWORD" in os.environ:
        settings["password"] = os.environ["XIUXIAN_MYSQL_PASSWORD"]
    return mysql.connector.connect(**settings)


def _locate(cursor, tables: set[str]) -> list[tuple[str, str]]:
    """``(schema, table)`` of the tables the file inserts into, in a stable order."""
    if not tables:
        return []
    placeholders = ",".join(["%s"] * len(tables))
    cursor.execute(
        "SELECT TABLE_SCHEMA, TABLE_NAME FROM information_schema.TABLES "
        f"WHERE TABLE_SCHEMA IN {SCHEMAS} AND TABLE_NAME IN ({placeholders}) ORDER BY TABLE_NAME",
        tuple(sorted(tables)),
    )
    return [(schema, name) for schema, name in cursor.fetchall()]


def _empty(cursor, located: list[tuple[str, str]]) -> None:
    for schema, name in located:
        if not _is_test_schema(schema):
            continue  # never a row of the real schemas
        try:
            cursor.execute(f"DELETE FROM {_quote(schema)}.{_quote(name)}")
        except mysql.connector.Error:
            # A table another session still holds (an open unit of work in
            # this process) keeps its rows after the bounded wait; the test
            # then reports a duplicate instead of the whole run stalling.
            cursor.connection.rollback()


def _release_idle_sessions() -> None:
    """Close the pooled sessions of this process before emptying tables.

    An idle pooled session keeps its transaction open, and with it the
    metadata lock on every table it touched; an emptying ``DELETE`` would wait
    for that lock.
    """
    try:
        from nonebot_plugin_xiuxian_2.infrastructure.database import mysql_uow
    except Exception:  # noqa: BLE001 - nothing to release when the module is unavailable
        return
    pool = getattr(mysql_uow, "_pool", None)
    if pool is not None:
        try:
            while True:
                pooled = pool.get_connection()
                try:
                    pooled._cnx.close()
                finally:
                    pooled.close()  # back into the (soon discarded) pool
        except Exception:  # noqa: BLE001 - PoolError once no idle session is left
            pass
    mysql_uow.close_pool()


@pytest.fixture(scope="module", autouse=True)
def _module_starts_empty():
    """Empty every table the plugin writes to, once before each test module.

    The per-test fixture below only covers the feature under test; rows an
    earlier module left in another feature's tables (for instance NewAPI
    history, whose startup migration then refuses) are cleared here.
    """
    if not MYSQL_CONFIGURED:
        yield
        return
    connection = _connect()
    cursor = connection.cursor()
    try:
        cursor.execute("SET SESSION lock_wait_timeout = 2")
        located = _locate(cursor, set(_written_tables()))
        _release_idle_sessions()
        _empty(cursor, located)
        yield
    finally:
        cursor.close()
        connection.close()


@pytest.fixture(autouse=True)
def _tables_the_test_writes_to_start_empty(request):
    """Empty the tables the test file and the feature under it write to.

    Runs before and after every test.
    """
    if not MYSQL_CONFIGURED:
        yield
        return
    try:
        source = pathlib.Path(request.node.path).read_text(encoding="utf-8")
    except OSError:
        source = ""
    tables = set(INSERT_TABLE.findall(source))
    # The code under test writes to tables of its own; a test needs them
    # empty as well, or rows left by an earlier test meet it as duplicates.
    try:
        path = pathlib.Path(request.node.path)
        written = _tables_written_by(source, path)
    except Exception:  # noqa: BLE001 - unknown range: clear every written table
        written = set(_written_tables())
    if not tables and not written:
        yield
        return
    connection = _connect()
    cursor = connection.cursor()
    try:
        # Bound the wait for a table lock; the server default is one day.
        cursor.execute("SET SESSION lock_wait_timeout = 2")
        located = sorted(set(_locate(cursor, tables | written)) | {(schema, name) for name in written for schema in _written_tables().get(name, ())})
        _release_idle_sessions()
        _empty(cursor, located)
        try:
            yield
        finally:
            _release_idle_sessions()
            _empty(cursor, located)
    finally:
        cursor.close()
        connection.close()
