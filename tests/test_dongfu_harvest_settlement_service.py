from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.dongfu.transaction_service import DongfuHarvestSettlementService
from tests.test_db_backend import db_backend


class DongfuHarvestSettlementTests(unittest.TestCase):

    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.game, self.player = root / "game.sqlite3", root / "player.sqlite3"
        self.slots = [
            {"slot": 1, "seed_id": 21001, "seed_name": "种子", "plant_start": "2026-07-13 09:00:00", "plant_finish": "2026-07-13 10:00:00", "fertilizer": 0},
            {"slot": 2, "seed_id": 0, "seed_name": "", "plant_start": "", "plant_finish": "", "fertilizer": 0},
        ]
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("u", 10))
            conn.execute("SELECT 1")
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO dongfu_status VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", ("u", 1, json.dumps(self.slots), 1, 21001, "2026-07-13 09:00:00", "2026-07-13 10:00:00", "snapshot"))
        self.service = DongfuHarvestSettlementService(self.game, self.player)
        self.items = [{"id": 1, "name": "材料", "type": "材料", "amount": 2}]

    def tearDown(self):
        self.temp_dir.cleanup()

    def harvest(self, operation_id="op", **overrides):
        values = dict(slots=self.slots, slot_numbers=[1], items=self.items, max_goods=99, settled_at="2026-07-13 10:01:00")
        values.update(overrides)
        return self.service.harvest(operation_id, "u", values["slots"], values["slot_numbers"], values["items"], values["max_goods"], values["settled_at"])

    def state(self):
        with db_backend.connection(self.game) as conn:
            item = conn.execute("SELECT goods_num,bind_num FROM back WHERE user_id=%s AND goods_id=%s", ("u", 1)).fetchone()
        with db_backend.connection(self.player) as conn:
            row = conn.execute("SELECT plant_slots,planting,harvest_settlement FROM dongfu_status WHERE user_id=%s", ("u",)).fetchone()
        return json.loads(row[0]), int(row[1]), str(row[2]), tuple(map(int, item)) if item else None


if __name__ == "__main__":
    unittest.main()
