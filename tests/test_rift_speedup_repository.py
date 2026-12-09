import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork, MigrationRunner
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema, build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.rift.application import RiftApplication
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_speedup_operations
from nonebot_plugin_xiuxian_2.features.rift.speedup_repository import RiftSpeedupSqlRepository
from tests.test_db_backend import db_backend


class RiftSpeedupRepositoryTests(unittest.TestCase):
    @staticmethod
    def _create_state(
        database: Path, *, migration: bool = True, include_bind_num: bool = True
    ) -> None:
        with db_backend.transaction(database) as conn:
            conn.execute("DROP TRIGGER reject_receipt")
            conn.execute("DROP TRIGGER reject_receipt")
            if include_bind_num:
                conn.execute("DROP TRIGGER reject_receipt")
            else:
                conn.execute("DROP TRIGGER reject_receipt")
            conn.execute("INSERT INTO rift_entries VALUES('u','{\"name\":\"test\",\"time\":100}','active',100)")
            conn.execute("INSERT INTO user_cd VALUES('u',3,'now',100)")
            if include_bind_num:
                conn.execute("INSERT INTO back VALUES('u',9,1,1)")
            else:
                conn.execute("INSERT INTO back VALUES('u',9,1)")
        if migration:
            with DatabaseUnitOfWork(database) as uow:
                apply_rift_speedup_operations(uow)


    def test_speedup_migration_is_game_only(self):
        migrations = build_migrations()
        routed = {
            key: {migration.version for migration in migrations_for_database(migrations, key)}
            for key in ("game_db", "player_db", "trade_db", "impart_db", "message_db")
        }

        self.assertIn("rift.004", routed["game_db"])
        for database_key in ("player_db", "trade_db", "impart_db", "message_db"):
            self.assertNotIn("rift.004", routed[database_key])


