from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.natal_treasure.transaction_service import ReawakenService
from tests.test_db_backend import db_backend


class ReawakenServiceTests(unittest.TestCase):

    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game = root / "game.sqlite3"
        self.player = root / "player.sqlite3"
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES (%s, %s, %s, %s, %s, %s)", ("user", 20009, "神秘经书", "神物", 2, 0))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO natal_treasure VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)", ("user", 1, "旧法宝", 5, 50, 600, 1, 0.1, 1, 2, 0.2, 3, 3, 0.3, 2, 1, 2, 3, 4, 5, 1, '{"a": 1}', '{"b": 1}'))
        self.service = ReawakenService(self.game, self.player)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def reawaken(self, operation_id, seed=7, cost=1, max_goods_num=1000):
        return self.service.reawaken(operation_id, "user", 20009, "神秘经书", "神物", cost, 3, max_goods_num, {1: (0.1, 0.2), 2: (0.3, 0.4)}, {1: ("一号",), 2: ("二号",)}, {2}, seed)

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = int(conn.execute("SELECT goods_num FROM back WHERE user_id=%s", ("user",)).fetchone()[0])
        with db_backend.connection(self.player) as conn:
            row = conn.execute("SELECT level, exp, max_exp, effect1_type, effect1_level, effect2_type, effect3_type, fate_revive_count, charge_status, soul_summon_count FROM natal_treasure WHERE user_id=%s", ("user",)).fetchone()
        return item, tuple(row)


if __name__ == "__main__":
    unittest.main()
