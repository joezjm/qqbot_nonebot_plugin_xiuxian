from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.plugin import build_migrations, migrations_for_database
from nonebot_plugin_xiuxian_2.features.tasks.application import TaskProgressApplication
from nonebot_plugin_xiuxian_2.features.tasks.migrations import (
    apply_task_claim,
    apply_task_claim_player,
    apply_task_claim_recovery,
    apply_task_progress,
)


class TaskProgressApplicationTest(unittest.TestCase):
    def test_task_schema_migrations_are_routed_to_their_owning_databases(self) -> None:
        migrations = build_migrations()
        game_versions = {
            item.version for item in migrations_for_database(migrations, "game_db")
        }
        player_versions = {
            item.version for item in migrations_for_database(migrations, "player_db")
        }
        self.assertNotIn("tasks.001", game_versions)
        self.assertIn("tasks.001", player_versions)
        self.assertIn("tasks.002", game_versions)
        self.assertNotIn("tasks.002", player_versions)
        self.assertIn("tasks.003", game_versions)
        self.assertNotIn("tasks.003", player_versions)
        self.assertNotIn("tasks.004", game_versions)
        self.assertIn("tasks.004", player_versions)


    def setUp(self) -> None:
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "player.db"
        self.application = TaskProgressApplication(self.database)

    def tearDown(self) -> None:
        self.temp.cleanup()

    def migrate(self) -> None:
        with DatabaseUnitOfWork(self.database, immediate=True) as uow:
            apply_task_progress(uow)


if __name__ == "__main__":
    unittest.main()
