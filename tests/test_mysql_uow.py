"""MySQL implementation of DatabaseUnitOfWork, run against a throwaway server.

The suite is skipped unless ``XIUXIAN_TEST_MYSQL_SOCKET`` (or
``XIUXIAN_TEST_MYSQL_HOST``) points at an instance that may be written to.
Every test uses its own ``t_<name>`` schema, created and dropped by the test.

    XIUXIAN_TEST_MYSQL_SOCKET=/tmp/xiuxian-mysql80/mysql.sock \
    XIUXIAN_TEST_MYSQL_USER=root python -m pytest tests/test_mysql_uow.py
"""

from __future__ import annotations

import json
import os
import math
from tests import mysql_client
import tempfile
import threading
import time
import unittest
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.features.logs.history_repository import MessageHistoryRepository
from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import (
    MySQLNotConfigured,
    read_settings,
    schema_for,
    schema_prefix,
)
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import (
    MySQLOperationalError,
    MySQLUnitOfWork,
    _text_value,
    close_pool,
)

# Table used by the unit-of-work tests (valid MySQL DDL).
TEST_TABLE = (
    "CREATE TABLE IF NOT EXISTS t ("
    "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY, "
    "k VARCHAR(64) NOT NULL, "
    "n DECIMAL(65,0) NOT NULL DEFAULT 0, "
    "UNIQUE KEY uk_k (k))"
)
from nonebot_plugin_xiuxian_2.infrastructure.database.uow import (
    DatabaseUnitOfWork,
    is_database_busy,
)

SOCKET = os.environ.get("XIUXIAN_TEST_MYSQL_SOCKET", "")
HOST = os.environ.get("XIUXIAN_TEST_MYSQL_HOST", "")
USER = os.environ.get("XIUXIAN_TEST_MYSQL_USER", "root")
SUPPORTED = bool(SOCKET or HOST)


class MySQLSettingsTests(unittest.TestCase):
    def test_option_file_password_is_not_overridden_by_implicit_empty_password(self) -> None:
        env = {
            "XIUXIAN_DB_BACKEND": "mysql",
            "XIUXIAN_MYSQL_USER": "root",
            "XIUXIAN_MYSQL_SOCKET": "/tmp/test-mysql.sock",
            "XIUXIAN_MYSQL_CONFIG": "/tmp/test-client.cnf",
        }
        with patch.dict(os.environ, env, clear=True):
            self.assertNotIn("password", read_settings())
            os.environ["XIUXIAN_MYSQL_PASSWORD"] = ""
            self.assertEqual(read_settings()["password"], "")
            os.environ["XIUXIAN_MYSQL_PASSWORD"] = "example-only"
            self.assertEqual(read_settings()["password"], "example-only")
        env.pop("XIUXIAN_MYSQL_CONFIG")
        with patch.dict(os.environ, env, clear=True):
            self.assertEqual(read_settings()["password"], "")


def _drop_schemas(prefix: str) -> None:
    import mysql.connector

    options = {"unix_socket": SOCKET} if SOCKET else {"host": HOST}
    cnx = mysql.connector.connect(user=USER, **options)
    cur = cnx.cursor()
    cur.execute("SELECT SCHEMA_NAME FROM information_schema.SCHEMATA WHERE SCHEMA_NAME LIKE %s", (f"{prefix}%",))
    for (name,) in cur.fetchall():
        cur.execute("SELECT 1")
    cnx.close()


class _MySQLEnv(unittest.TestCase):
    """Shared set-up: MySQL environment, two throwaway schemas, clean-up.

    Not collected on its own (no ``test`` methods). Subclasses decide whether
    to skip when no server is configured.
    """

    def setUp(self) -> None:
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.db_a = root / "muow_a.db"
        self.db_b = root / "muow_b.db"
        self.schema_a, self.schema_b = "t_muow_a", "t_muow_b"
        _drop_schemas("t_muow")
        env = {
            "XIUXIAN_DB_BACKEND": "mysql",
            "XIUXIAN_MYSQL_USER": USER,
        }
        if SOCKET:
            env["XIUXIAN_MYSQL_SOCKET"] = SOCKET
        else:
            env["XIUXIAN_MYSQL_HOST"] = HOST
        self._saved = {key: os.environ.get(key) for key in env}
        os.environ.update(env)
        close_pool()

    def tearDown(self) -> None:
        close_pool()
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        try:
            _drop_schemas("t_muow")
        finally:
            self.directory.cleanup()

    def _create(self, database=None) -> None:
        # Schema is created outside any transaction: a unit of work refuses DDL.
        mysql_client.require_tables(database or self.db_a, [TEST_TABLE])


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLWithoutLegacyFilesTests(_MySQLEnv):
    """Fresh MySQL installs have no ``.db`` files; repositories must not gate on them."""


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLSessionCursorTests(_MySQLEnv):
    """Read repositories hand ``uow.connection`` to presenters that call ``cursor()``.

    On legacy engine that object is a ``mysql_client.Connection``. The admin message panel and
    the log page failed on MySQL with ``'_Session' object has no attribute
    'cursor'`` because the session only offered commit/rollback.
    """

    def _create(self, database=None) -> None:
        mysql_client.require_tables(database or self.db_a, [
            "SELECT 1"


,
            "SELECT 1"
,
        ])


    def test_session_cursor_refuses_statements_after_the_unit_closes(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            cursor = uow.connection.cursor()
            self.assertIsNotNone(cursor.execute("SELECT COUNT(*) AS c FROM messages").fetchone())
        with self.assertRaises(RuntimeError):
            cursor.execute("SELECT 1")


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLMainQualifierTests(_MySQLEnv):
    """the legacy engine's ``main``/``temp`` qualifiers are the current schema on MySQL too.

    Left untranslated, ``SELECT ... FROM main.t`` reaches MySQL as an unknown
    database; through a prepared statement the driver reports that as ``2006
    MySQL server has gone away``, which reads like a dead connection.
    """

    def _row(self, sql: str, params: Any = ()) -> dict:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            row = uow.query_one(sql, params)
            self.assertIsNotNone(row, sql)
            return dict(row)


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLIndexPragmaTests(_MySQLEnv):
    """Index shape checks read ``PRAGMA index_list`` / ``index_info`` on any backend."""


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLCoreMigrationTests(_MySQLEnv):
    """The legacy core runner must verify, not create, schema on MySQL.

    A unit of work refuses DDL there, so the runner used to abort every command
    on a freshly imported deployment (``xiuxian_schema_migrations does not
    exist``) and would have aborted again on the first hot index.
    """

    CORE_TABLES = [
        "SELECT 1"

,
        "CREATE UNIQUE INDEX idx_user_xiuxian_user_id_unique ON user_xiuxian(user_id)",
        "SELECT 1",
        "SELECT 1"
,
    ]

    def _count(self, sql: str) -> int:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            return int(next(iter(dict(uow.query_one(sql)).values())))


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLUnitOfWorkTests(_MySQLEnv):

    # -- construction ------------------------------------------------------


    # -- reads and writes ---------------------------------------------------


    # -- transaction semantics ---------------------------------------------


    # -- values ------------------------------------------------------------


    # -- locking -----------------------------------------------------------


    # -- attached schemas --------------------------------------------------


    # -- legacy engine-only statements --------------------------------------------


    def test_unconfigured_endpoint_is_reported(self) -> None:
        os.environ.pop("XIUXIAN_MYSQL_SOCKET", None)
        os.environ.pop("XIUXIAN_MYSQL_HOST", None)
        os.environ["XIUXIAN_MYSQL_USER"] = ""
        with self.assertRaises(MySQLNotConfigured):
            with DatabaseUnitOfWork(self.db_a):
                pass


class BinaryProtocolTextValueTests(unittest.TestCase):
    def test_bytes_of_a_text_column_are_decoded(self) -> None:
        self.assertEqual(_text_value(b"10001"), "10001")
        self.assertEqual(_text_value(bytearray("测试群".encode())), "测试群")

    def test_other_values_and_undecodable_bytes_are_returned_as_is(self) -> None:
        for value in (None, "s", 7, Decimal("1.5")):
            self.assertIs(_text_value(value), value)
        raw = b"\xff\xfe"
        self.assertIs(_text_value(raw), raw)


ISOLATED = bool(os.environ.get("XIUXIAN_MYSQL_SCHEMA_PREFIX") and os.environ.get("XIUXIAN_MYSQL_USER"))


@unittest.skipUnless(ISOLATED, "needs the isolated test schemas (XIUXIAN_MYSQL_SCHEMA_PREFIX)")
class PreparedTextColumnTests(unittest.TestCase):
    """A nullable ``utf8mb4_bin`` VARCHAR came back as ``bytes`` from the prepared cursor.

    The message panel's session list selects ``adapter`` / ``target_id`` / ``user_id``
    that way and the page failed with ``Object of type bytes is not JSON serializable``.
    """

    def setUp(self) -> None:
        schema, _ = schema_for("message.db")
        # The guard of the shared fixture: writes only ever reach a prefixed schema.
        self.assertTrue(schema.startswith(schema_prefix()), schema)
        with DatabaseUnitOfWork("message.db") as uow:
            uow.execute(
                "INSERT INTO messages (adapter, bot_id, direction, scene, group_id, group_name, user_id, "
                "username, nickname, avatar, content, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                ("OneBot", "bot-1", "recv", "group", "10001", "测试群", "20002", "甲", "甲", "", "你好", "2026-12-28 10:00:00"),
            )

    def test_nullable_varchar_columns_are_text(self) -> None:
        columns = ("adapter", "group_id", "user_id", "scene", "bot_id", "group_name")
        with DatabaseUnitOfWork("message.db", read_only=True) as uow:
            row = uow.query_one(f"SELECT {', '.join(columns)} FROM messages WHERE group_id = ?", ("10001",))
            self.assertEqual([type(row[name]).__name__ for name in columns], ["str"] * len(columns))
            self.assertEqual((row["group_id"], row["user_id"], row["group_name"]), ("10001", "20002", "测试群"))

    def test_session_list_is_json_serializable(self) -> None:
        result = MessageHistoryRepository("message.db").sessions(scene="group")
        self.assertTrue(result["success"])
        self.assertEqual(len(result["rows"]), 1)
        json.dumps(result, ensure_ascii=False)


if __name__ == "__main__":
    unittest.main()
