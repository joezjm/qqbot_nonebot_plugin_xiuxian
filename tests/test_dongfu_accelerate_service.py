from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dongfu.transaction_service import DongfuAccelerateService
from tests.test_db_backend import db_backend


class DongfuAccelerateServiceTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        self.slots = [{"slot": 1, "seed_id": 21001, "seed_name": "青灵草种", "plant_start": "2026-07-13 10:00:00", "plant_finish": "2026-07-13 12:00:00", "fertilizer": 0}]
        self.expected_slots = json.dumps(self.slots, ensure_ascii=False)
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO back VALUES (%s,%s,%s)", ("u", 21005, 2))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO dongfu_status VALUES (%s,%s,%s,%s,%s,%s,%s)", ("u", 1, self.expected_slots, 1, 21001, "2026-07-13 10:00:00", "2026-07-13 12:00:00"))
        self.service = DongfuAccelerateService(self.game, self.player)

    def tearDown(self):
        self.temp_dir.cleanup()

    def accelerate(self, operation_id="op", **overrides):
        values = dict(slots=self.expected_slots, slot_no=1, item_id=21005, now="2026-07-13 11:00:00", finish="2026-07-13 11:00:00")
        values.update(overrides)
        return self.service.accelerate(operation_id, "u", values["slots"], values["slot_no"], values["item_id"], values["now"], values["finish"])

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = conn.execute("SELECT goods_num FROM back WHERE user_id=%s AND goods_id=%s", ("u", 21005)).fetchone()
        with db_backend.connection(self.player) as conn:
            row = conn.execute("SELECT plant_slots,plant_finish FROM dongfu_status WHERE user_id=%s", ("u",)).fetchone()
        return int(item[0]), json.loads(row[0])[0]["plant_finish"], str(row[1])


if __name__ == "__main__":
    unittest.main()
