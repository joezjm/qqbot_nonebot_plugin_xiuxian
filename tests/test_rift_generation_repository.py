from __future__ import annotations

import hashlib
import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import apply_platform_schema, build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.rift.application import RiftApplication
from nonebot_plugin_xiuxian_2.features.rift.generation_repository import RiftGenerationSqlRepository
from nonebot_plugin_xiuxian_2.features.rift.migrations import apply_rift_world_generation


class TestRiftGenerationRepository(unittest.TestCase):
    @staticmethod
    def _prepare(database: Path, *, migration: bool = True) -> None:
        with DatabaseUnitOfWork(database) as uow:
            apply_platform_schema(uow)
            if migration:
                apply_rift_world_generation(uow)

    @staticmethod
    def _plan(name: str = "东玄域", *, participants: list[str] | None = None) -> dict:
        return {
            "name": name,
            "rank": 1,
            "time": 60,
            "target_nodes": [{"node_id": "trial-1", "node_name": "问心台"}],
            "l_user_id": participants or [],
        }


    def test_existing_application_ledger_payload_replays_without_conflict(self):
        with tempfile.TemporaryDirectory() as temp:
            database = Path(temp) / "game.db"
            self._prepare(database)

            class LegacyGenerationRepository:
                def invoke(self, action, operation_id, user_id, **kwargs):
                    return {
                        "status": "applied",
                        "state": {
                            "rift_key": kwargs["rift_key"],
                            "generation_id": operation_id,
                            "rift_data": kwargs["rift_plan"],
                            "participants": (),
                            "revision": 1,
                        },
                    }

            plan = self._plan()
            old_application = RiftApplication(
                database,
                Path(temp) / "player.db",
                repository=LegacyGenerationRepository(),
            )
            old_result = old_application.generate(
                operation_id="legacy-web-generation",
                rift_key="global",
                rift_plan=plan,
            )
            current_application = RiftApplication(database, Path(temp) / "player.db")
            replay = current_application.generate(
                operation_id="legacy-web-generation",
                rift_key="global",
                rift_plan=plan,
            )

            self.assertTrue(old_result.ok)
            self.assertTrue(replay.ok)
            self.assertTrue(replay.replayed)
            self.assertEqual(replay.data["state"]["generation_id"], "legacy-web-generation")


    def test_registered_manual_scheduled_and_startup_paths_use_application(self):
        source = Path(
            'nonebot_plugin_xiuxian_2/features/rift/presentation/rift_commands.py'
        ).read_text(encoding="utf-8")
        manual = source[source.index("async def create_rift(") : source.index("@explore_rift.handle")]
        scheduled_dispatch = source[
            source.index("async def scheduled_rift_generation(") : source.index(
                "async def generate_rift_for_group("
            )
        ]
        scheduled = source[
            source.index("async def generate_rift_for_group(") : source.index("def _rift_progress_snapshot")
        ]
        startup = source[
            source.index("async def read_rift_(") : source.index("# 定时任务生成秘境")
        ]
        assert "rift_application.generate(" in manual
        assert "await generate_rift_for_group()" in scheduled_dispatch
        assert "rift_application.generate(" in scheduled
        assert "rift_application.current_world(" in startup
        assert "rift_application.bootstrap_world(" in startup
        assert "_rift_entry_service()" not in source
        assert "RiftEntryService" not in source

    def test_world_generation_migration_is_game_only(self):
        migrations = build_migrations()
        routed = {
            key: {migration.version for migration in migrations_for_database(migrations, key)}
            for key in ("game_db", "player_db", "trade_db", "impart_db", "message_db")
        }

        self.assertIn("rift.005", routed["game_db"])
        for database_key in ("player_db", "trade_db", "impart_db", "message_db"):
            self.assertNotIn("rift.005", routed[database_key])
