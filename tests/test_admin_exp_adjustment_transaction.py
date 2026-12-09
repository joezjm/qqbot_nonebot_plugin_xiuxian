import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.admin.transaction_service import (
    AdminExpAdjustmentService,
)
from tests.test_db_backend import db_backend


class AdminExpAdjustmentTransactionTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "game.db"
        with db_backend.transaction(self.database) as conn:
            conn.execute("INSERT INTO user_xiuxian VALUES(%s,%s,%s)", ("u1", 100, 50))
        self.service = AdminExpAdjustmentService(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def adjust(self, operation_id="exp-op", expected=100, delta=25):
        return self.service.adjust(
            operation_id, "admin-1", "u1", expected, delta, target_name="测试道友"
        )


if __name__ == "__main__":
    unittest.main()
