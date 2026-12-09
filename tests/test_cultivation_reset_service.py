import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.lunhui.transaction_service import (
    CultivationResetService,
)
from tests.test_db_backend import db_backend


class CultivationResetServiceTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute(
                "SELECT 1"

            )
            conn.execute(
                "INSERT INTO user_xiuxian VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                ("u", "感气境中期", 900, 7, 99, 300, 500, 80),
            )
        self.service = CultivationResetService(self.database)

    def tearDown(self):
        self.temp.cleanup()


