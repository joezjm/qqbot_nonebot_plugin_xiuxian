import tempfile
import unittest
from pathlib import Path

import nonebot
nonebot.init()
from nonebot_plugin_xiuxian_2.features.impart.transaction_service import CardComposeService
from tests.test_db_backend import db_backend


class CardComposeServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "impart.db"
        with db_backend.transaction(self.db) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO impart_cards VALUES (%s,%s,%s)", ("u", "源卡", 6))
            conn.execute("INSERT INTO impart_cards VALUES (%s,%s,%s)", ("u", "目标卡", 1))
        self.service = CardComposeService(self.db)

    def tearDown(self):
        self.temp.cleanup()

    def state(self):
        with db_backend.connection(self.db) as conn:
            return dict(conn.execute("SELECT card_name,quantity FROM impart_cards WHERE user_id=%s", ("u",)).fetchall())


if __name__ == "__main__":
    unittest.main()
