from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.natal_treasure.transaction_service import ForgetEffectService
from tests.test_db_backend import db_backend


class ForgetEffectServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)",
                ("user", 20009, "神秘经书", "神物", 2, 0),
            )
        with db_backend.transaction(self.player) as conn:
            conn.execute(
                "SELECT 1"


            )
            conn.execute(
                "INSERT INTO natal_treasure VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                ("user", 1, 1, 0.1, 1, 2, 0.2, 3, 0, 0.0, 0),
            )
        self.service = ForgetEffectService(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def forget(self, operation_id, effect_type=2, cost=1, max_goods_num=1000):
        return self.service.forget(
            operation_id, "user", effect_type, 20009, "神秘经书", "神物",
            cost, 3, max_goods_num,
        )

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = conn.execute(
                "SELECT goods_num FROM back WHERE user_id=%s AND goods_id=%s",
                ("user", 20009),
            ).fetchone()
        with db_backend.connection(self.player) as conn:
            effect = conn.execute(
                "SELECT effect2_type, effect2_base_value, effect2_level "
                "FROM natal_treasure WHERE user_id=%s", ("user",),
            ).fetchone()
        return int(item[0]), (int(effect[0]), float(effect[1]), int(effect[2]))


if __name__ == "__main__":
    unittest.main()
