from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema, build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.rift.application import RiftApplication
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_termination_operations
from nonebot_plugin_xiuxian_2.features.rift.termination_repository import RiftTerminationSqlRepository


class TestRiftTerminationRepository(unittest.TestCase):
    snapshot = {"name": "trial", "rank": 2, "time": 30}

    @classmethod
    def _prepare(cls, database: Path, *, migration: bool = True) -> None:
        with DatabaseUnitOfWork(database) as uow:
            apply_platform_schema(uow)
            if migration:
                apply_rift_termination_operations(uow)
            uow.execute(
                "SELECT 1"
            )
            uow.execute(
                "SELECT 1"

            )
            uow.execute(
                "INSERT INTO rift_entries VALUES(?,?,?)",
                ("u", json.dumps(cls.snapshot, ensure_ascii=False, sort_keys=True), "active"),
            )
            uow.execute("INSERT INTO user_cd VALUES('u',3,'now','30')")


    def test_termination_handler_uses_feature_application(self):
        source = Path(
            'nonebot_plugin_xiuxian_2/features/rift/presentation/rift_commands.py'
        ).read_text(encoding="utf-8")
        handler = source[
            source.index("async def break_rift_(") : source.index("async def use_rift_key(")
        ]

        self.assertIn("rift_application.replay_termination(", handler)
        self.assertIn("rift_application.terminate(", handler)
        self.assertNotIn("_rift_termination_service()", handler)

    def test_termination_migration_is_game_only(self):
        migrations = build_migrations()
        routed = {
            key: {migration.version for migration in migrations_for_database(migrations, key)}
            for key in ("game_db", "player_db", "trade_db", "impart_db", "message_db")
        }

        self.assertIn("rift.006", routed["game_db"])
        for database_key in ("player_db", "trade_db", "impart_db", "message_db"):
            self.assertNotIn("rift.006", routed[database_key])
