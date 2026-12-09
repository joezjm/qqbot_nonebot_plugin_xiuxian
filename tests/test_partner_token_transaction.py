import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.buff.transaction_service import PartnerTokenUseService
from tests.test_db_backend import db_backend


class PartnerTokenUseTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game = root / "game.db"
        self.player = root / "player.db"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES(%s,%s,%s,%s)", ("u", 9001, 5, 2))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO partner_two_exp_usage VALUES(%s,%s)", ("u", 3))
        self.service = PartnerTokenUseService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def apply(self, operation="op", *, requested=2, items=5, used=3):
        return self.service.apply(operation, "u", 9001, requested_count=requested, expected_item_count=items, expected_used_count=used)

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id='u'").fetchone()
        with db_backend.connection(self.player) as conn:
            used = conn.execute("SELECT used_count FROM partner_two_exp_usage WHERE user_id='u'").fetchone()[0]
        return tuple(item), int(used)


if __name__ == "__main__":
    unittest.main()
