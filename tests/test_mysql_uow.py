"""MySQL implementation of DatabaseUnitOfWork, run against a throwaway server.

The suite is skipped unless ``XIUXIAN_TEST_MYSQL_SOCKET`` (or
``XIUXIAN_TEST_MYSQL_HOST``) points at an instance that may be written to.
Every test uses its own ``t_<name>`` schema, created and dropped by the test.

    XIUXIAN_TEST_MYSQL_SOCKET=/tmp/xiuxian-mysql80/mysql.sock \
    XIUXIAN_TEST_MYSQL_USER=root python -m pytest tests/test_mysql_uow.py
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_settings import MySQLNotConfigured, read_settings
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import (
    MySQLOperationalError,
    MySQLUnitOfWork,
    apply_ddl,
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
        cur.execute(f"DROP DATABASE `{name}`")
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
        db_backend.set_dialect("mysql")

    def tearDown(self) -> None:
        close_pool()
        for key, value in self._saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        db_backend.set_dialect("sqlite")
        try:
            _drop_schemas("t_muow")
        finally:
            self.directory.cleanup()

    def _create(self, database=None) -> None:
        # Schema is created outside any transaction: a unit of work refuses DDL.
        apply_ddl(database or self.db_a, [TEST_TABLE])


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLWithoutSQLiteFilesTests(_MySQLEnv):
    """Fresh MySQL installs have no ``.db`` files; repositories must not gate on them."""

    def test_entertainment_rooms_restore_and_save_without_a_sqlite_file(self) -> None:
        from nonebot_plugin_xiuxian_2.features.entertainment.room_repository import (
            EntertainmentRoomSqlRepository,
        )

        self.db_a = Path(self.directory.name) / "muow_rooms.db"
        self.assertFalse(self.db_a.exists())
        apply_ddl(self.db_a, [
            "CREATE TABLE entertainment_game_rooms("
            "game_type VARCHAR(16) NOT NULL,room_id VARCHAR(64) NOT NULL,"
            "status VARCHAR(32) NOT NULL,state_json LONGTEXT NOT NULL,"
            "updated_at VARCHAR(32) NOT NULL,PRIMARY KEY(game_type,room_id))"
        ])
        repository = EntertainmentRoomSqlRepository(self.db_a)

        self.assertEqual(
            {game: [] for game in ("gomoku", "half_ten", "minesweeper")},
            repository.list_all_states(),
        )
        state = {
            "room_id": "r1", "creator_id": "u1", "player_black": "u1", "player_white": None,
            "player_names": {"u1": "one"}, "current_player": "u1",
            "board": [[0] * 15 for _ in range(15)], "moves": [], "status": "waiting",
            "winner": None, "create_time": "2026-10-05 00:00:00", "last_move_time": None,
        }
        repository.save_state("gomoku", "r1", state)
        self.assertEqual(["r1"], [row["room_id"] for row in repository.list_states("gomoku")])
        self.assertTrue(repository.delete_state("gomoku", "r1"))
        self.assertEqual([], repository.list_states("gomoku"))
        self.assertFalse(self.db_a.exists())


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLSessionCursorTests(_MySQLEnv):
    """Read repositories hand ``uow.connection`` to presenters that call ``cursor()``.

    On SQLite that object is a ``sqlite3.Connection``. The admin message panel and
    the log page failed on MySQL with ``'_Session' object has no attribute
    'cursor'`` because the session only offered commit/rollback.
    """

    def _create(self, database=None) -> None:
        apply_ddl(database or self.db_a, [
            "CREATE TABLE messages("
            "id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,"
            "adapter VARCHAR(32) NOT NULL,scene VARCHAR(32) NOT NULL,"
            "group_id VARCHAR(64),group_name VARCHAR(255),user_id VARCHAR(64),bot_id VARCHAR(64),"
            "username VARCHAR(255),nickname VARCHAR(255),avatar TEXT,"
            "content TEXT,direction VARCHAR(16) NOT NULL,"
            "message_id VARCHAR(128),reference_id VARCHAR(128),reply_used_count INT DEFAULT 0,"
            "created_at DATETIME NOT NULL)",
            "CREATE TABLE user_nicknames("
            "user_id VARCHAR(64) PRIMARY KEY,username VARCHAR(255) NOT NULL)",
        ])

    def test_presenter_cursor_runs_in_the_unit_with_the_sqlite_dialect(self) -> None:
        from nonebot_plugin_xiuxian_2.features.logs.history_repository import MessageHistoryRepository

        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            for index, (group, name) in enumerate((("g1", "Alice"), ("g2", "Bob"))):
                uow.execute(
                    "INSERT INTO messages(adapter,scene,group_id,group_name,user_id,username,"
                    "content,direction,created_at) VALUES(?,?,?,?,?,?,?,?,?)",
                    ("QQ", "group", group, f"Group {group}", f"u{index}", name,
                     f"hello {index}", "recv", "2026-12-08 10:00:00"),
                )
            uow.execute(
                "INSERT INTO user_nicknames(user_id,username) VALUES(?,?)", ("u0", "Alice Nick")
            )

        seen = {}

        def presenter(rows, conn):
            conn.row_factory = None
            cur = conn.cursor()
            cur.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='user_nicknames'")
            seen["nicknames_table"] = cur.fetchone() is not None
            cur.execute("SELECT user_id FROM user_nicknames WHERE user_id = ?", ("u0",))
            seen["nickname_row"] = cur.fetchone()
            return rows

        result = MessageHistoryRepository(self.db_a).sessions(presenter=presenter)

        self.assertTrue(result["success"], result)
        self.assertEqual(["g2", "g1"], [row["target_id"] for row in result["rows"]])
        self.assertTrue(seen["nicknames_table"])
        self.assertEqual(seen["nickname_row"]["user_id"], "u0")

    def test_session_cursor_refuses_statements_after_the_unit_closes(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            cursor = uow.connection.cursor()
            self.assertIsNotNone(cursor.execute("SELECT COUNT(*) AS c FROM messages").fetchone())
        with self.assertRaises(RuntimeError):
            cursor.execute("SELECT 1")


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLMainQualifierTests(_MySQLEnv):
    """SQLite's ``main``/``temp`` qualifiers are the current schema on MySQL too.

    Left untranslated, ``SELECT ... FROM main.t`` reaches MySQL as an unknown
    database; through a prepared statement the driver reports that as ``2006
    MySQL server has gone away``, which reads like a dead connection.
    """

    def _row(self, sql: str, params: Any = ()) -> dict:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            row = uow.query_one(sql, params)
            self.assertIsNotNone(row, sql)
            return dict(row)

    def test_main_and_temp_qualifiers_resolve_to_the_current_schema(self) -> None:
        self._create()
        apply_ddl(self.db_b, [TEST_TABLE])
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO main.t(k, n) VALUES(?, ?)", ("in-a", 7))
            uow.execute("INSERT INTO temp.t(k, n) VALUES(?, ?)", ("also-a", 9))
            uow.execute('ATTACH DATABASE ? AS "other"', (str(self.db_b),))
            uow.execute("INSERT INTO other.t(k, n) VALUES(?, ?)", ("in-b", 1))
        self.assertEqual(2, self._row("SELECT COUNT(*) AS n FROM main.t")["n"])
        self.assertEqual(9, self._row("SELECT n FROM temp.t WHERE k=?", ("also-a",))["n"])
        self.assertEqual(7, self._row("SELECT n FROM main.t WHERE k=?", ("in-a",))["n"])
        # Nothing leaked into the other schema: ``temp`` is not a shared scratch area.
        self.assertEqual(0, self._row("SELECT COUNT(*) AS n FROM `t_muow_b`.t WHERE k=?", ("in-a",))["n"])

    def test_attached_alias_still_wins_over_the_fixed_qualifiers(self) -> None:
        self._create()
        apply_ddl(self.db_b, [TEST_TABLE])
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute('ATTACH DATABASE ? AS "temp"', (str(self.db_b),))
            uow.execute("INSERT INTO temp.t(k, n) VALUES(?, ?)", ("in-b", 3))
            uow.execute("INSERT INTO main.t(k, n) VALUES(?, ?)", ("in-a", 4))
        self.assertEqual(0, self._row("SELECT COUNT(*) AS n FROM `t_muow_a`.t WHERE k=?", ("in-b",))["n"])
        self.assertEqual(3, self._row("SELECT n FROM `t_muow_b`.t WHERE k=?", ("in-b",))["n"])
        self.assertEqual(4, self._row("SELECT n FROM `t_muow_a`.t WHERE k=?", ("in-a",))["n"])

    def test_unqualified_and_ordinary_columns_are_untouched(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t(k, n) VALUES(?, ?)", ("k", 1))
            self.assertEqual(1, dict(uow.query_one("SELECT COUNT(*) AS n FROM t"))["n"])
        # A word that merely starts with ``main`` is not a qualifier.
        self.assertEqual(1, self._row("SELECT main_table.c AS n FROM (SELECT 1 AS c) main_table")["n"])


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLIndexPragmaTests(_MySQLEnv):
    """Index shape checks read ``PRAGMA index_list`` / ``index_info`` on any backend."""

    def test_index_pragmas_and_dungeon_team_gates_without_partial_indexes(self) -> None:
        from nonebot_plugin_xiuxian_2.features.dungeon.team_repository import DungeonTeamRepository

        self.db_a = Path(self.directory.name) / "muow_idx.db"
        apply_ddl(self.db_a, [
            "CREATE TABLE teams(user_id VARCHAR(64), team_id VARCHAR(64), team_name VARCHAR(64),"
            "group_id VARCHAR(64), leader VARCHAR(64), members TEXT, create_time VARCHAR(32),"
            "max_members INT, description TEXT, version INT, PRIMARY KEY(team_id, user_id))",
            "CREATE TABLE dungeon_team_invites(invite_id VARCHAR(64) PRIMARY KEY, team_id VARCHAR(64),"
            "inviter_id VARCHAR(64), invitee_id VARCHAR(64), group_id VARCHAR(64), created_at VARCHAR(32),"
            "expires_at VARCHAR(32), status VARCHAR(16), consumed_at VARCHAR(32),"
            "resolved_operation_id VARCHAR(64), bot_id VARCHAR(64), source_message_id VARCHAR(64),"
            "notification_scene VARCHAR(32))",
            "CREATE TABLE dungeon_team_members(team_id VARCHAR(64), member_id VARCHAR(64),"
            "version INT, PRIMARY KEY(team_id, member_id))",
            "CREATE INDEX dungeon_team_invites_expiry_idx ON dungeon_team_invites(expires_at, invite_id)",
            "CREATE INDEX dungeon_team_members_member_idx ON dungeon_team_members(member_id, team_id)",
            "CREATE TABLE dungeon_team_operations(operation_id VARCHAR(64), payload TEXT,"
            " result_status VARCHAR(16), team_id VARCHAR(64), result_json TEXT, action VARCHAR(32))",
            "CREATE TABLE team_cd(user_id VARCHAR(64), join_cd_until INT, had_first_join INT)",
            "CREATE TABLE dungeon_team_exit_operations(operation_id VARCHAR(64), payload TEXT, result_json TEXT)",
            "CREATE TABLE player_dungeon_status(user_id VARCHAR(64), dungeon_status VARCHAR(32))",
        ])
        with DatabaseUnitOfWork(self.db_a, read_only=True, timeout=0) as uow:
            names = {str(row["name"]) for row in uow.query_all("PRAGMA main.index_list(dungeon_team_members)")}
            self.assertIn("dungeon_team_members_member_idx", names)
            self.assertTrue(all(not row["partial"] for row in uow.query_all("PRAGMA index_list(dungeon_team_members)")))
            self.assertEqual(["expires_at", "invite_id"], [
                str(row["name"]) for row in uow.query_all("PRAGMA main.index_info(dungeon_team_invites_expiry_idx)")
            ])
            self.assertEqual(["member_id", "team_id"], [
                str(row["name"]) for row in uow.query_all("PRAGMA index_info(dungeon_team_members_member_idx)")
            ])
            # cid is the column's ordinal in its table: team_id is 0, member_id is 1.
            self.assertEqual([1, 0], [int(row["cid"]) for row in uow.query_all("PRAGMA index_info(dungeon_team_members_member_idx)")])
            self.assertTrue(DungeonTeamRepository._schema_ready(uow))
            self.assertTrue(DungeonTeamRepository._member_index_ready(uow))
            self.assertTrue(DungeonTeamRepository._invite_expiry_schema_ready(uow))
        batch = DungeonTeamRepository(self.db_a).due_invites(0)
        self.assertEqual("ok", batch.status)
        self.assertEqual([], list(batch.invites))


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLCoreMigrationTests(_MySQLEnv):
    """The legacy core runner must verify, not create, schema on MySQL.

    A unit of work refuses DDL there, so the runner used to abort every command
    on a freshly imported deployment (``xiuxian_schema_migrations does not
    exist``) and would have aborted again on the first hot index.
    """

    CORE_TABLES = [
        "CREATE TABLE user_xiuxian(id BIGINT AUTO_INCREMENT PRIMARY KEY, user_id VARCHAR(153),"
        " user_name VARCHAR(191), exp BIGINT, stone BIGINT, level VARCHAR(32), root_level INT,"
        " power BIGINT, sect_id BIGINT)",
        "CREATE UNIQUE INDEX idx_user_xiuxian_user_id_unique ON user_xiuxian(user_id)",
        "CREATE TABLE xiuxian_schema_migrations(version VARCHAR(191) PRIMARY KEY, applied_at VARCHAR(32) NOT NULL)",
        "CREATE TABLE xiuxian_numeric_rank_generation(singleton BIGINT PRIMARY KEY, generation BIGINT NOT NULL DEFAULT 0,"
        " exp_generation BIGINT NOT NULL DEFAULT 0, stone_generation BIGINT NOT NULL DEFAULT 0)",
    ]

    def _count(self, sql: str) -> int:
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            return int(next(iter(dict(uow.query_one(sql)).values())))

    def test_runner_records_versions_without_creating_schema_or_seeding_generation(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.game_migrations import (
            CORE_MIGRATIONS,
            run_core_migrations,
        )

        # No hot index, no user_cd/sects/back/buffinfo table: only what the
        # migration step is required to provide.
        apply_ddl(self.db_a, self.CORE_TABLES)

        applied = run_core_migrations(self.db_a)
        self.assertEqual([version for version, _ in CORE_MIGRATIONS], applied)
        self.assertEqual([], run_core_migrations(self.db_a))
        self.assertEqual(len(CORE_MIGRATIONS), self._count("SELECT COUNT(*) FROM xiuxian_schema_migrations"))

        # Without the SQLite-only counting triggers a seeded row would never
        # advance and cached exact ranks would go stale; it must stay empty.
        self.assertEqual(0, self._count("SELECT COUNT(*) FROM xiuxian_numeric_rank_generation"))

        # Nothing was created behind the migration step's back.
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            names = {
                str(row["name"])
                for row in uow.query_all(
                    "SELECT index_name AS name FROM information_schema.statistics "
                    "WHERE table_schema = ? AND table_name = 'user_xiuxian'",
                    (self.schema_a,),
                )
            }
            triggers = [
                str(row["name"])
                for row in uow.query_all(
                    "SELECT trigger_name AS name FROM information_schema.triggers WHERE trigger_schema = ?",
                    (self.schema_a,),
                )
            ]
        self.assertEqual({"PRIMARY", "idx_user_xiuxian_user_id_unique"}, names)
        self.assertEqual([], triggers)

    def test_missing_migration_table_names_the_repair_step(self) -> None:
        from nonebot_plugin_xiuxian_2.infrastructure.database.game_migrations import run_core_migrations

        apply_ddl(self.db_a, [statement for statement in self.CORE_TABLES if "xiuxian_schema_migrations" not in statement])
        with self.assertRaisesRegex(RuntimeError, "install_macos.sh update"):
            run_core_migrations(self.db_a)
        # A refused run leaves no partial record behind.
        with self.assertRaises(Exception):
            self._count("SELECT COUNT(*) FROM xiuxian_schema_migrations")


@unittest.skipUnless(SUPPORTED, "needs XIUXIAN_TEST_MYSQL_SOCKET or XIUXIAN_TEST_MYSQL_HOST")
class MySQLUnitOfWorkTests(_MySQLEnv):

    # -- construction ------------------------------------------------------

    def test_mysql_backend_yields_the_mysql_unit_of_work(self) -> None:
        self.assertEqual(db_backend.get_database_backend(), "mysql")
        uow = DatabaseUnitOfWork(self.db_a)
        self.assertIsInstance(uow, MySQLUnitOfWork)
        self.assertEqual(uow.schema, self.schema_a)

    def test_dispatch_honours_the_environment_not_a_typo(self) -> None:
        os.environ["XIUXIAN_DB_BACKEND"] = "postgres"
        with self.assertRaises(ValueError):
            db_backend.get_database_backend()

    # -- reads and writes ---------------------------------------------------

    def test_rows_are_indexable_and_dict_able(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("first", 2 ** 63 + 5))
        with DatabaseUnitOfWork(self.db_a) as uow:
            row = uow.query_one("SELECT id, k, n FROM t WHERE k = ?", ("first",))
            self.assertEqual(row["k"], "first")
            self.assertEqual(int(row["n"]), 2 ** 63 + 5)
            self.assertEqual(dict(row)["k"], "first")
            raw = uow.execute("SELECT id, k, n FROM t WHERE k = ?", ("first",)).fetchone()
            self.assertEqual(raw[1], "first")
            self.assertEqual(raw[0], 1)
            self.assertIsNone(uow.query_one("SELECT id FROM t WHERE k = ?", ("absent",)))
            self.assertEqual(len(uow.query_all("SELECT id FROM t")), 1)

    def test_question_marks_and_literal_percent_coexist(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("a%b",))
            uow.execute("INSERT INTO t (k) VALUES (?)", ("zzz",))
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t WHERE k LIKE ?", ("%a%",))["c"], 1)
            self.assertEqual(uow.query_one("SELECT 'a%' AS l, ? AS p", ("x",))["l"], "a%")

    def test_cursor_exposes_rowcount_and_lastrowid(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            cursor = uow.execute("INSERT INTO t (k) VALUES (?)", ("one",))
            self.assertEqual(cursor.rowcount, 1)
            self.assertEqual(cursor.lastrowid, 1)
            self.assertEqual(uow.execute("INSERT IGNORE INTO t (k) VALUES (?)", ("one",)).rowcount, 0)

    def test_executemany(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.executemany("INSERT INTO t (k) VALUES (?)", [("a",), ("b",), ("c",)])
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 3)

    # -- transaction semantics ---------------------------------------------

    def test_exit_without_exception_commits(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("kept",))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertIsNotNone(uow.query_one("SELECT 1 FROM t WHERE k = ?", ("kept",)))

    def test_exit_with_exception_rolls_back(self) -> None:
        self._create()
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("gone",))
                raise RuntimeError("boom")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_early_commit_survives_a_later_exception(self) -> None:
        self._create()
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("committed",))
                uow.commit()
                uow.execute("INSERT INTO t (k) VALUES (?)", ("rolled_back",))
                raise RuntimeError("after commit")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual([r["k"] for r in uow.query_all("SELECT k FROM t ORDER BY k")], ["committed"])

    def test_connection_rollback_discards_pending_writes(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("pending",))
            uow.connection.rollback()
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_savepoint_rolls_back_only_the_nested_part(self) -> None:
        self._create()
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k) VALUES (?)", ("outer",))
            with self.assertRaises(ValueError):
                with uow.savepoint("inner"):
                    uow.execute("INSERT INTO t (k) VALUES (?)", ("inner",))
                    raise ValueError("discard me")
            uow.execute("INSERT INTO t (k) VALUES (?)", ("after",))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual([r["k"] for r in uow.query_all("SELECT k FROM t ORDER BY k")], ["after", "outer"])

    def test_read_only_rejects_writes(self) -> None:
        self._create()
        with self.assertRaises(Exception):
            with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("nope",))
        # Nothing was written, and the pool hands out a healthy connection next.
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_read_only_on_missing_schema_reports_missing_database(self) -> None:
        with self.assertRaises(FileNotFoundError):
            with DatabaseUnitOfWork(self.directory.name + "/muow_missing.db", read_only=True):
                pass

    # -- values ------------------------------------------------------------

    def test_int_wider_than_int64_round_trips_exactly(self) -> None:
        self._create()
        value = 10 ** 40 + 7
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("wide", value))
            uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("edge", 2 ** 64))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(int(uow.query_one("SELECT n FROM t WHERE k = ?", ("wide",))["n"]), value)
            self.assertEqual(int(uow.query_one("SELECT n FROM t WHERE k = ?", ("edge",))["n"]), 2 ** 64)

    def test_value_beyond_decimal_range_is_refused_before_the_server(self) -> None:
        self._create()
        with self.assertRaises(ValueError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("INSERT INTO t (k, n) VALUES (?, ?)", ("huge", 10 ** 66))
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    # -- locking -----------------------------------------------------------

    def test_immediate_serializes_writers_and_releases_on_exit(self) -> None:
        self._create()
        entered = threading.Event()
        release = threading.Event()

        def holder():
            with DatabaseUnitOfWork(self.db_a, immediate=True) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("holder",))
                entered.set()
                release.wait(10)

        thread = threading.Thread(target=holder)
        thread.start()
        self.assertTrue(entered.wait(10))
        try:
            started = time.monotonic()
            with self.assertRaises(MySQLOperationalError) as caught:
                with DatabaseUnitOfWork(self.db_a, immediate=True, timeout=1):
                    pass
            self.assertTrue(is_database_busy(caught.exception))
            self.assertGreaterEqual(time.monotonic() - started, 0.9)
        finally:
            release.set()
            thread.join(10)
        # The lock went away with the first transaction, and the row was committed.
        started = time.monotonic()
        with DatabaseUnitOfWork(self.db_a, immediate=True, timeout=1) as uow:
            self.assertEqual(uow.query_one("SELECT k FROM t")["k"], "holder")
        self.assertLess(time.monotonic() - started, 0.9)

    def test_lock_survives_early_commit_until_exit(self) -> None:
        self._create()
        entered = threading.Event()
        release = threading.Event()

        def holder():
            with DatabaseUnitOfWork(self.db_a, immediate=True) as uow:
                uow.execute("INSERT INTO t (k) VALUES (?)", ("first",))
                uow.commit()
                entered.set()
                release.wait(10)

        thread = threading.Thread(target=holder)
        thread.start()
        self.assertTrue(entered.wait(10))
        try:
            with self.assertRaises(MySQLOperationalError):
                with DatabaseUnitOfWork(self.db_a, immediate=True, timeout=1):
                    pass
        finally:
            release.set()
            thread.join(10)

    # -- attached schemas --------------------------------------------------

    def test_attached_schema_rolls_back_together(self) -> None:
        self._create()
        self._create(self.db_b)
        with self.assertRaises(RuntimeError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.attach_database(self.db_b, "other")
                uow.execute("INSERT INTO t (k) VALUES (?)", ("a-row",))
                uow.execute("INSERT INTO other.t (k) VALUES (?)", ("b-row",))
                raise RuntimeError("abort both")
        with DatabaseUnitOfWork(self.db_a, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)
        with DatabaseUnitOfWork(self.db_b, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT COUNT(*) c FROM t")["c"], 0)

    def test_attached_schema_commits_together(self) -> None:
        self._create()
        self._create(self.db_b)
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.attach_database(self.db_b, "other")
            uow.execute("INSERT INTO t (k) VALUES (?)", ("a-row",))
            uow.execute("INSERT INTO other.t (k) VALUES (?)", ("b-row",))
        with DatabaseUnitOfWork(self.db_b, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT k FROM t")["k"], "b-row")

    def test_attach_statement_form_and_alias_rewrite(self) -> None:
        self._create()
        self._create(self.db_b)
        with DatabaseUnitOfWork(self.db_a) as uow:
            uow.execute('ATTACH DATABASE ? AS "muow_b"', (str(self.db_b),))
            uow.execute("INSERT INTO muow_b.t (k) VALUES (?)", ("via_alias",))
        with DatabaseUnitOfWork(self.db_b, read_only=True) as uow:
            self.assertEqual(uow.query_one("SELECT k FROM t")["k"], "via_alias")

    # -- SQLite-only statements --------------------------------------------

    def test_an_unsupported_pragma_is_rejected_loudly(self) -> None:
        self._create()
        with self.assertRaises(NotImplementedError):
            with DatabaseUnitOfWork(self.db_a) as uow:
                uow.execute("PRAGMA integrity_check")

    def test_unconfigured_endpoint_is_reported(self) -> None:
        os.environ.pop("XIUXIAN_MYSQL_SOCKET", None)
        os.environ.pop("XIUXIAN_MYSQL_HOST", None)
        os.environ["XIUXIAN_MYSQL_USER"] = ""
        with self.assertRaises(MySQLNotConfigured):
            with DatabaseUnitOfWork(self.db_a):
                pass


class SqlitePathUnchangedTests(unittest.TestCase):
    """The default (SQLite) backend must behave exactly as before."""

    def setUp(self) -> None:
        self._saved = os.environ.pop("XIUXIAN_DB_BACKEND", None)
        db_backend.set_dialect("sqlite")

    def tearDown(self) -> None:
        if self._saved is not None:
            os.environ["XIUXIAN_DB_BACKEND"] = self._saved
        db_backend.set_dialect("sqlite")

    def test_sqlite_backend_still_yields_the_sqlite_unit_of_work(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            database = str(Path(directory) / "sqlite_keep.db")
            self.assertEqual(db_backend.get_database_backend(), "sqlite")
            uow = DatabaseUnitOfWork(database)
            self.assertNotIsInstance(uow, MySQLUnitOfWork)
            self.assertIs(type(uow), DatabaseUnitOfWork)
            with uow as unit:
                unit.execute("CREATE TABLE t (k TEXT PRIMARY KEY)")
                unit.execute("INSERT INTO t VALUES (?)", ("kept",))
            connection = sqlite3.connect(database)
            self.assertEqual(connection.execute("SELECT k FROM t").fetchall(), [("kept",)])
            connection.close()


if __name__ == "__main__":
    unittest.main()
