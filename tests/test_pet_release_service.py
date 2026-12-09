from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetReleaseService
from tests.test_db_backend import db_backend


class PetReleaseServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        root = Path(self.temp.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"

            )
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_pet VALUES ('u','active','active')")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_pet_item VALUES ('u','active',1000,1)")
            conn.execute("INSERT INTO player_pet_item VALUES ('u','bag',500,0)")
        self.service = PetReleaseService(self.game, self.player)

    def tearDown(self):
        self.temp.cleanup()

    def release(self, operation="release", uid="active", exp=1000, refund=1, max_goods=99, active=True):
        return self.service.release(operation, "u", uid, exp, 9, refund, max_goods, active)

    def state(self):
        with db_backend.connection(self.player) as conn:
            meta = tuple(conn.execute("SELECT active_uid,active FROM player_pet WHERE user_id='u'").fetchone())
            pets = [tuple(row) for row in conn.execute("SELECT uid,is_active FROM player_pet_item ORDER BY uid")]
        with db_backend.connection(self.game) as conn:
            row = conn.execute("SELECT goods_num FROM back WHERE user_id='u' AND goods_id=9").fetchone()
        return meta, pets, None if row is None else int(row[0])


if __name__ == "__main__":
    unittest.main()
