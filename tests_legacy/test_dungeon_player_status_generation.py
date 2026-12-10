from __future__ import annotations

from tests import mysql_client
import tempfile
import unittest
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.core.errors import DomainError
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import apply_dungeon_explore_player_schema
from nonebot_plugin_xiuxian_2.features.dungeon.reset_repository import DungeonResetSqlRepository


class DungeonPlayerStatusGenerationTests(unittest.TestCase):
    def prepare(self, directory):
        database = Path(directory) / "player.db"
        with DatabaseUnitOfWork(database) as uow:
            apply_dungeon_explore_player_schema(uow)
        repository = DungeonResetSqlRepository(database)
        repository.reset("generation-1", "2026-11-20", "manual", lambda: {
            "dungeon_id": "trial", "dungeon_name": "Trial", "total_layers": 5,
        })
        repository.ensure_player_status("player")
        return repository


    def test_only_different_publication_identity_initializes_existing_player(self):
        for field, value in (("dungeon_id", "old"), ("last_reset_date", "2026-11-19"),
                             ("reset_generation", 0), ("reset_operation_id", "old-generation")):
            with self.subTest(field=field), tempfile.TemporaryDirectory() as directory:
                repository = self.prepare(directory)
                with DatabaseUnitOfWork(repository.database) as uow:
                    uow.execute(f"UPDATE player_dungeon_status SET dungeon_status='exploring',current_layer=2,{field}=? WHERE user_id='player'", (value,))
                actual = repository.ensure_player_status("player")
                self.assertEqual(actual, {"dungeon_id": "trial", "dungeon_name": "Trial", "dungeon_status": "not_started",
                                          "current_layer": 0, "total_layers": 5, "last_reset_date": "2026-11-20",
                                          "reset_generation": 1, "reset_operation_id": "generation-1"})
                with DatabaseUnitOfWork(repository.database, read_only=True) as uow:
                    self.assertEqual(uow.query_one("SELECT * FROM player_dungeon_status WHERE user_id='player'"),
                                     {"user_id": "player", **actual})


if __name__ == "__main__":
    unittest.main()
