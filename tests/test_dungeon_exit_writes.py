from __future__ import annotations

import json
from tests import mysql_client
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nonebot_plugin_xiuxian_2.infrastructure.database import DatabaseUnitOfWork
from nonebot_plugin_xiuxian_2.features.dungeon.application import DungeonApplication
from nonebot_plugin_xiuxian_2.features.dungeon.migrations import apply_dungeon_explore_player_schema, apply_dungeon_session


class DungeonExitWriteTests(unittest.TestCase):
    def prepare(self, directory):
        player, game = Path(directory) / "player.db", Path(directory) / "game.db"
        with DatabaseUnitOfWork(player) as uow:
            apply_dungeon_explore_player_schema(uow)
            apply_dungeon_session(uow)
            uow.execute("INSERT INTO player_dungeon_status VALUES('actor','trial','Trial','exploring',2,5,'2026-11-20',1,'generation-1')")
            uow.execute("INSERT INTO player_dungeon_status VALUES('other','trial','Trial','not_started',0,5,'2026-11-20',1,'generation-1')")
        with DatabaseUnitOfWork(game) as uow:
            uow.execute("DROP TRIGGER exit_fault")
            uow.execute("INSERT INTO user_xiuxian VALUES('actor',100)")
        app = DungeonApplication(game, player)
        expected = {"dungeon_id": "trial", "dungeon_status": "exploring", "current_layer": 2, "total_layers": 5,
                    "last_reset_date": "2026-11-20", "reset_generation": 1, "reset_operation_id": "generation-1"}
        return app, expected, {"dungeon_id": "trial", "date": "2026-11-20"}

    def state(self, app):
        with DatabaseUnitOfWork(app.player_database, read_only=True) as uow:
            players = uow.query_all("SELECT * FROM player_dungeon_status ORDER BY user_id")
            receipts = uow.query_all("SELECT * FROM dungeon_session_operations ORDER BY operation_id")
        with DatabaseUnitOfWork(app.game_database, read_only=True) as uow:
            assets = uow.query_all("SELECT * FROM user_xiuxian ORDER BY user_id")
        return players, receipts, assets


if __name__ == "__main__":
    unittest.main()
