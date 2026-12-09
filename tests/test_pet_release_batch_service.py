from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.pet.transaction_service import PetReleaseService
from tests.test_db_backend import db_backend


class PetReleaseBatchServiceTests(unittest.TestCase):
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
            conn.execute("INSERT INTO player_pet VALUES ('u',NULL,NULL)")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO player_pet_item VALUES ('u','a',1000,0)")
            conn.execute("INSERT INTO player_pet_item VALUES ('u','b',2000,0)")
        self.service = PetReleaseService(self.game, self.player)
        self.snapshot = [
            {"uid": "a", "total_exp": 1000, "is_active": 0},
            {"uid": "b", "total_exp": 2000, "is_active": 0},
        ]

    def tearDown(self):
        self.temp.cleanup()

    def release(self, operation="batch", **overrides):
        values = {"pets": self.snapshot, "refund": 3, "max_goods": 99}
        values.update(overrides)
        return self.service.release_batch(
            operation, "u", values["pets"], 9, "灵髓", "特殊道具", values["refund"], values["max_goods"]
        )

    def state(self):
        with db_backend.connection(self.player) as conn:
            count = int(conn.execute("SELECT COUNT(*) FROM player_pet_item").fetchone()[0])
        with db_backend.connection(self.game) as conn:
            row = conn.execute("SELECT goods_num FROM back WHERE user_id='u' AND goods_id=9").fetchone()
        return count, None if row is None else int(row[0])


if __name__ == "__main__":
    unittest.main()
