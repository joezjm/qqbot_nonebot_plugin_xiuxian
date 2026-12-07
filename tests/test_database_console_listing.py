"""The admin database console must list the tables that really exist on the active backend."""

from __future__ import annotations

import unittest
from unittest.mock import patch

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.adapters.web import core as web_core  # noqa: E402

MAIN = {
    "user_xiuxian": {"name": "user_xiuxian", "fields": ["id", "stone"], "primary_key": "id"},
    "back": {"name": "back", "fields": ["user_id", "goods_id"], "primary_key": ["user_id", "goods_id"]},
    "activity_boss_damage": {"name": "activity_boss_damage", "fields": ["activity_key", "user_id"], "primary_key": None},
    "activity_config_operations": {"name": "activity_config_operations", "fields": ["operation_id"], "primary_key": "operation_id"},
}
IMPART = {"xiuxian_impart": {"name": "xiuxian_impart", "fields": ["id"], "primary_key": "id"}}
PLAYER = {"user_cd": {"name": "user_cd", "fields": ["user_id"], "primary_key": "user_id"}}
TRADE = {"stalls": {"name": "stalls", "fields": ["id"], "primary_key": "id"}}


class DatabaseConsoleListingTests(unittest.TestCase):
    def test_mysql_lists_real_schema_tables_and_schema_names(self) -> None:
        def by_path(path: object) -> dict:
            return {web_core.DATABASE: MAIN, web_core.IMPART_DB: IMPART}.get(path, {})  # type: ignore[dict-item]

        with (
            patch.object(web_core.db_backend, "get_active_database_backend", return_value="mysql"),
            patch.object(web_core, "get_database_tables", side_effect=by_path),
            patch.object(web_core, "get_dynamic_player_tables", return_value=PLAYER),
            patch.object(web_core, "get_dynamic_trade_tables", return_value=TRADE),
        ):
            tables = web_core.get_config_tables()

        self.assertEqual(["user_xiuxian", "back"], list(tables["主数据库"]["tables"]))
        self.assertEqual(["activity_boss_damage"], list(tables["活动数据库"]["tables"]))
        self.assertEqual(["activity_config_operations"], list(tables["活动配置事件数据库"]["tables"]))
        self.assertEqual(IMPART, tables["虚神界数据库"]["tables"])
        self.assertEqual(PLAYER, tables["游戏数据库"]["tables"])
        self.assertEqual(TRADE, tables["交易数据库"]["tables"])
        # The legacy activity split files were folded into the main schema.
        self.assertEqual("mysql:game_data", tables["主数据库"]["label"])
        self.assertEqual("mysql:game_data", tables["活动配置事件数据库"]["label"])
        self.assertEqual("mysql:impart_data", tables["虚神界数据库"]["label"])
        self.assertEqual("mysql:player_data", tables["游戏数据库"]["label"])
        self.assertEqual("mysql:trade_data", tables["交易数据库"]["label"])
        # ``path`` must stay the logical database: the table view resolves through it.
        self.assertIs(web_core.DATABASE, tables["主数据库"]["path"])
        self.assertIs(web_core.DATABASE, tables["活动配置事件数据库"]["path"])
        self.assertIs(web_core.IMPART_DB, tables["虚神界数据库"]["path"])
        self.assertIs(web_core.PLAYER_DB, tables["游戏数据库"]["path"])
        self.assertIs(web_core.TRADE_DB, tables["交易数据库"]["path"])
        self.assertIs(web_core.ACTIVITY_DB, tables["活动数据库"]["path"])

    def test_sqlite_keeps_the_preset_console_groups(self) -> None:
        with (
            patch.object(web_core.db_backend, "get_active_database_backend", return_value="sqlite"),
            patch.object(web_core, "get_database_tables", side_effect=AssertionError("preset lists expected")),
        ):
            tables = web_core.get_config_tables()
        self.assertIn("user_xiuxian", tables["主数据库"]["tables"])
        # Unchanged legacy shape: the SQLite file is passed through as a Path.
        self.assertEqual(web_core.DATABASE, tables["主数据库"]["path"])


class BackendStorageErrorTests(unittest.TestCase):
    def test_active_backend_decides_the_storage_exception_classes(self) -> None:
        import sqlite3

        from nonebot_plugin_xiuxian_2.features.database_backups.application import DatabaseBackupApplication
        from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import MySQLOperationalError

        with patch.object(db_backend, "get_active_database_backend", return_value="sqlite"):
            self.assertEqual((sqlite3.Error,), db_backend.storage_errors())
            self.assertEqual((sqlite3.OperationalError,), db_backend.operational_errors())
        with patch.object(db_backend, "get_active_database_backend", return_value="mysql"):
            self.assertIn(MySQLOperationalError, db_backend.storage_errors())
            self.assertIn(MySQLOperationalError, db_backend.operational_errors())
        self.assertEqual((sqlite3.Error,), db_backend.storage_errors())

    def test_missing_schema_is_recognised_on_both_backends(self) -> None:
        import sqlite3

        from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend
        from nonebot_plugin_xiuxian_2.infrastructure.database.mysql_uow import MySQLOperationalError

        self.assertTrue(db_backend.is_missing_schema_error(sqlite3.OperationalError("no such table: user_xiuxian")))
        self.assertTrue(db_backend.is_missing_schema_error(sqlite3.OperationalError("no such column: stone")))
        self.assertTrue(db_backend.is_missing_schema_error(MySQLOperationalError("table player_data.user_xiuxian does not exist", 1146)))
        self.assertTrue(db_backend.is_missing_schema_error(RuntimeError("Unknown column 'stone' in 'field list'")))
        self.assertFalse(db_backend.is_missing_schema_error(MySQLOperationalError("database is locked", 1205)))
        self.assertFalse(db_backend.is_missing_schema_error(sqlite3.OperationalError("database is locked")))

    def test_database_file_backup_is_refused_instead_of_silently_empty_on_mysql(self) -> None:
        from nonebot_plugin_xiuxian_2.features.database_backups.application import DatabaseBackupApplication
        from nonebot_plugin_xiuxian_2.infrastructure.database import backend as db_backend

        repository = unittest.mock.Mock()
        runtime = unittest.mock.Mock()
        application = DatabaseBackupApplication(repository, runtime)
        with patch.object(db_backend, "get_active_database_backend", return_value="mysql"):
            for result in (
                application.create_backup(),
                application.restore_local_backup("db_backup_20261006_010203.zip", ["player"]),
                application.restore_cloud_backup("db_backup_20261006_010203.zip", ["player"]),
            ):
                self.assertFalse(result[0])
                self.assertIn("MySQL", result[1])
        repository.create_local_backup.assert_not_called()
        repository.stage_restore.assert_not_called()
        repository.download_cloud_backup.assert_not_called()


if __name__ == "__main__":
    unittest.main()
