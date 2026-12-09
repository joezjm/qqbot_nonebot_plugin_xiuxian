from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.mixelixir.transaction_service import MixelixirRefineRewardService
from tests.test_db_backend import db_backend


class RefineRewardServiceTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.game, self.player = root / "game.db", root / "player.db"
        expected = {"丹药控火": 1, "炼丹记录": {"丹": 1}, "炼丹经验": 2}
        updated = {"丹药控火": 2, "炼丹记录": {"丹": 2}, "炼丹经验": 3}
        with db_backend.transaction(self.game) as conn:
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s)", ("u",))
            conn.execute("SELECT 1")
            conn.execute("SELECT 1")
            conn.execute("INSERT INTO mixelixir_refine_tasks (task_id,user_id,status,reward_id,reward_name,reward_quantity,expected_mix_state,updated_mix_state) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", ("task", "u", "ready", 3, "丹", 2, json.dumps(expected, ensure_ascii=False), json.dumps(updated, ensure_ascii=False)))
        with db_backend.transaction(self.player) as conn:
            conn.execute("SELECT 1")
            conn.execute('INSERT INTO mix_elixir_info VALUES (%s,%s,%s,%s)', ("u", "1", json.dumps({"丹": 1}, ensure_ascii=False, sort_keys=True), "2"))
        self.service = MixelixirRefineRewardService(self.game, self.player)

    def tearDown(self):
        self.tmp.cleanup()

    def claim(self, op="op", capacity=99):
        return self.service.claim(op, "u", "task", capacity)

    def scalar(self, db, sql):
        with db_backend.connection(db) as conn:
            row = conn.execute(sql).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
