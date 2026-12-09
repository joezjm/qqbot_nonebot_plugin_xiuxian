import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.compatibility.legacy_dungeon_session import DungeonSessionService
from nonebot_plugin_xiuxian_2.features.dungeon.transaction_service import (
    DungeonSessionResult as ShimDungeonSessionResult,
    DungeonSessionService as ShimDungeonSessionService,
)
from tests.test_db_backend import db_backend


class DungeonSessionServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.database = Path(self.temp_dir.name) / "player.sqlite3"
        with db_backend.transaction(self.database) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_dungeon_status VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", ("u", "d1", "not_started", 2, 5, "2026-07-13", 3, "reset-3"))
        self.service = DungeonSessionService(self.database)
        self.expected = {"dungeon_id": "d1", "dungeon_status": "not_started", "current_layer": 2, "total_layers": 5, "last_reset_date": "2026-07-13", "reset_generation": 3, "reset_operation_id": "reset-3"}
        self.dungeon = {"dungeon_id": "d1", "date": "2026-07-13"}

    def tearDown(self):
        self.temp_dir.cleanup()

    def status(self):
        with db_backend.connection(self.database) as conn:
            return str(conn.execute("SELECT dungeon_status FROM player_dungeon_status WHERE user_id=%s", ("u",)).fetchone()[0])


if __name__ == "__main__":
    unittest.main()
