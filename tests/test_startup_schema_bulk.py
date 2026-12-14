"""Startup schema work reads the system tables in bulk instead of once per name."""

from __future__ import annotations

import ast
import unittest
from pathlib import Path
from unittest import mock

from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
from nonebot_plugin_xiuxian_2.infrastructure.database import game_migrations
from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_connection import MySQLConnection

PACKAGE = Path(__file__).parents[1] / "nonebot_plugin_xiuxian_2/infrastructure/database"


def _method_source(path: Path, class_name: str, method_name: str) -> str:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and node.name == class_name:
            for item in node.body:
                if isinstance(item, ast.FunctionDef) and item.name == method_name:
                    return ast.get_source_segment(path.read_text(encoding="utf-8"), item)
    raise AssertionError(f"{class_name}.{method_name} was renamed")


class _Fetched:
    def __init__(self, rows) -> None:
        self.rows = rows
        self.rowcount = 0

    def fetchall(self):
        return list(self.rows)

    def fetchone(self):
        return self.rows[0] if self.rows else None


class _Unit:
    schema = "game_data"
    _alias_schemas = ()
    connection = None

    def __init__(self) -> None:
        self.calls: list[str] = []

    def execute(self, sql, params=()):
        self.calls.append(sql)
        lowered = sql.lower()
        if "information_schema.columns" in lowered:
            return _Fetched([("user_xiuxian", "user_id"), ("user_xiuxian", "exp"), ("user_cd", "user_id")])
        if "information_schema.statistics" in lowered:
            return _Fetched([("user_xiuxian", "idx_user_xiuxian_user_id_unique")])
        return _Fetched([])

    def __exit__(self, *_exc) -> None:
        return None


def _connection(case: unittest.TestCase) -> tuple[MySQLConnection, _Unit]:
    conn = MySQLConnection("xiuxian.db")
    unit = _Unit()

    def reopen(self) -> _Unit:
        self._unit = unit
        self._failed = False
        self._dirty = False
        return unit

    # A buffered read releases the unit; the next statement reopens it. Patching
    # ``_open`` keeps this test away from any real database, configured or not.
    patcher = mock.patch.object(MySQLConnection, "_open", reopen)
    patcher.start()
    case.addCleanup(patcher.stop)
    return conn, unit


class ConnectionSchemaCacheTests(unittest.TestCase):
    def test_schema_checks_read_the_system_tables_twice(self) -> None:
        conn, unit = _connection(self)
        self.assertTrue(conn.table_exists("USER_XIUXIAN"))
        self.assertFalse(conn.table_exists("missing"))
        self.assertTrue(conn.index_exists("user_xiuxian", "IDX_USER_XIUXIAN_USER_ID_UNIQUE"))
        self.assertFalse(conn.index_exists("user_cd", "idx_user_cd_user_id"))
        self.assertEqual(2, len(unit.calls))
        self.assertIn("information_schema.columns", unit.calls[0].lower())
        self.assertIn("information_schema.statistics", unit.calls[1].lower())

    def test_a_write_drops_the_cached_names(self) -> None:
        conn, unit = _connection(self)
        conn.table_exists("user_xiuxian")
        conn.execute("UPDATE user_cd SET create_time = NULL WHERE user_id = %s", ("1",))
        conn.commit()
        conn.table_exists("user_xiuxian")
        self.assertEqual(2, sum("information_schema.columns" in call.lower() for call in unit.calls))

    def test_a_failed_statement_drops_the_cached_names(self) -> None:
        conn, _ = _connection(self)
        conn.table_exists("user_xiuxian")
        with mock.patch.object(_Unit, "execute", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                conn.execute("UPDATE user_cd SET create_time = NULL")
        self.assertIsNone(conn._schema_columns)


class StartupCheckTests(unittest.TestCase):
    def test_check_data_reads_in_bulk_and_scans_no_table(self) -> None:
        source = _method_source(PACKAGE / "game_storage.py", "XiuxianDateManage", "_check_data")
        self.assertIn("db_backend.table_infos(", source)
        self.assertIn("db_backend.index_names(", source)
        self.assertNotIn("select count(1)", source)
        self.assertNotIn("from user_xiuxian\"", source)
        self.assertNotIn("UPDATE user_cd", source)

    def test_required_names_raise_only_when_absent(self) -> None:
        tree = ast.parse((PACKAGE / "game_storage.py").read_text(encoding="utf-8"))
        store = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "XiuxianDateManage")
        wanted = {"_require_table", "_require_column"}
        kept = [n for n in store.body if isinstance(n, ast.FunctionDef) and n.name in wanted]
        self.assertEqual(wanted, {n.name for n in kept})
        namespace = {"db_backend": db_backend}
        exec(compile(ast.Module(body=kept, type_ignores=[]), "game_storage", "exec"), namespace)
        infos = {"user_xiuxian": [(0, "id", "INTEGER", 1, None, 1), (1, "User_Id", "TEXT", 1, None, 0)]}
        namespace["_require_table"](None, infos, "USER_XIUXIAN")
        namespace["_require_column"](None, infos, "user_xiuxian", "user_id")
        with self.assertRaises(db_backend.OperationalError):
            namespace["_require_table"](None, infos, "sects")
        with self.assertRaises(db_backend.OperationalError):
            namespace["_require_column"](None, infos, "user_xiuxian", "sect_id")
        with self.assertRaises(db_backend.OperationalError):
            namespace["_require_column"](None, infos, "back", "goods_id")

    def test_migration_versions_are_read_once(self) -> None:
        calls: list[str] = []

        class Cursor:
            def execute(self, sql, params=()) -> None:
                calls.append(sql)

            def fetchall(self):
                return [("20260707_0001_runtime_marker",)]

        conn = mock.Mock()
        conn.cursor.return_value = Cursor()
        recorded = game_migrations._applied_migrations(conn)
        self.assertEqual({"20260707_0001_runtime_marker"}, recorded)
        self.assertEqual(1, len(calls))
        for version, _ in game_migrations.CORE_MIGRATIONS:
            self.assertEqual(version in recorded, game_migrations._migration_applied(conn, version, recorded))
        self.assertEqual(1, len(calls))


class BulkIndexNamesTests(unittest.TestCase):
    def test_names_are_lower_cased_and_grouped_by_table(self) -> None:
        rows = [("User_Xiuxian", "idx_a"), ("user_xiuxian", "IDX_B"), ("user_cd", "idx_c")]
        with mock.patch.object(db_backend, "_information_schema_rows", return_value=rows) as query:
            self.assertEqual(
                {"user_xiuxian": {"idx_a", "idx_b"}, "user_cd": {"idx_c"}},
                db_backend.index_names("xiuxian.db"),
            )
        self.assertEqual(1, query.call_count)


if __name__ == "__main__":
    unittest.main()
