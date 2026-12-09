import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.training.transaction_service import TrainingCompletionService
from tests.test_db_backend import db_backend


class TrainingCompletionServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s)", ("u", 1, 10))
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO training VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", ("u", "11", "2026-07-13 01:00:00", "10", "0", "11", "old", "{}"))
        self.service = TrainingCompletionService(self.game, self.player)
        self.expected = {"progress": 11, "last_time": "2026-07-13 01:00:00", "points": 10, "completed": 0, "max_progress": 11, "last_event": "old", "weekly_purchases": {}}
        self.updated = {"progress": 0, "last_time": "2026-07-13 02:00:00", "points": 1010, "completed": 1, "max_progress": 12, "last_event": "done", "weekly_purchases": {}}

    def tearDown(self): self.temp_dir.cleanup()


