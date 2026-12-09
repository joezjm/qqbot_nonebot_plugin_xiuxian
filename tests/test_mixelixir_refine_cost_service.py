from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import nonebot

nonebot.init()

from nonebot_plugin_xiuxian_2.features.mixelixir.transaction_service import MixelixirRefineCostService
from tests.test_db_backend import db_backend


class RefineCostServiceTests(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "game.db"
        recipe = [{"recipe_key": "r", "materials": [{"id": 1, "quantity": 2}], "furnace": {"id": 2}, "reward_id": 3, "reward_name": "丹"}]
        with db_backend.transaction(self.db) as conn:
            conn.execute("DELETE FROM mixelixir_refine_tasks")
            conn.execute("INSERT INTO user_xiuxian VALUES (%s,%s)", ("u", 1))
            conn.execute("DELETE FROM mixelixir_refine_tasks")
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,%s)", ("u", 1, "草", "药材", 3))
            conn.execute("INSERT INTO back VALUES (%s,%s,%s,%s,%s)", ("u", 2, "炉", "炼丹炉", 1))
            conn.execute("DELETE FROM mixelixir_refine_tasks")
            conn.execute("INSERT INTO mixelixir_recipe_sets VALUES (%s,%s,%s,%s,%s,%s)", ("u", "set", 1, json.dumps([[1, "草", 3]]), json.dumps([[2, "炉", 1]]), json.dumps(recipe, ensure_ascii=False)))
        self.service = MixelixirRefineCostService(self.db)

    def tearDown(self):
        self.tmp.cleanup()

    def start(self, op="op", quantity=2):
        return self.service.start(op, "u", "set", "r", 1, quantity, {"exp": 0}, {"exp": 1})

    def scalar(self, sql):
        with db_backend.connection(self.db) as conn:
            row = conn.execute(sql).fetchone()
            return row[0] if row else None


if __name__ == "__main__":
    unittest.main()
