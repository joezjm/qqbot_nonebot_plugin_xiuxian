import json
import tempfile
import unittest
from pathlib import Path

import nonebot
nonebot.init()

from nonebot_plugin_xiuxian_2.features.training.transaction_service import TrainingEventService
from tests.test_db_backend import db_backend


class TrainingEventServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(); root = Path(self.temp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s,%s,%s,%s)", ("u", 100, 200, 80, 40))
            conn.execute("SELECT 1")
        self.expected = {"progress": 0, "last_time": "None", "points": 0, "completed": 0, "max_progress": 0, "last_event": "", "weekly_purchases": {}}
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO training VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", ("u",0,"None",0,0,0,"",json.dumps({})))
        self.service = TrainingEventService(self.game, self.player)

    def tearDown(self): self.temp.cleanup()


if __name__ == "__main__": unittest.main()
